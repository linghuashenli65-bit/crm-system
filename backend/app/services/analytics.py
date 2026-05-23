"""数据分析服务 - 自然语言转SQL并生成ECharts图表"""

import json
import re
from typing import Optional
from sqlalchemy import text
from app.core.logging_config import logger


def validate_sql(sql: str) -> tuple[bool, str]:
    """
    验证SQL语句，只允许SELECT语句。
    返回: (是否有效, 错误信息)
    """
    sql = sql.strip()
    
    # 检查是否为空
    if not sql:
        return False, "SQL语句不能为空"
    
    # 检查是否包含危险关键词
    dangerous_keywords = [
        'INSERT', 'UPDATE', 'DELETE', 'DROP', 'CREATE', 'ALTER',
        'TRUNCATE', 'EXEC', 'EXECUTE', 'GRANT', 'REVOKE', 'UNION',
        'INTO', 'OUTFILE', 'DUMPFILE', 'LOAD_FILE', 'BENCHMARK',
        'SLEEP', 'SHUTDOWN'
    ]
    
    sql_upper = sql.upper()
    for keyword in dangerous_keywords:
        # 匹配完整单词
        pattern = r'\b' + keyword + r'\b'
        if re.search(pattern, sql_upper):
            return False, f"禁止使用: {keyword}"
    
    # 检查是否以SELECT开头
    if not re.match(r'^\s*SELECT', sql_upper, re.IGNORECASE):
        return False, "只允许SELECT语句"
    
    # 检查是否有分号（允许末尾分号）
    if ';' in sql[6:-1] if len(sql) > 7 else False:
        return False, "禁止使用分号"
    
    # 去除末尾分号
    sql = sql.rstrip(';')
    
    return True, ""


def parse_table_structure(session) -> str:
    """获取数据库表结构信息，用于SQL生成参考"""
    try:
        # 查询所有表
        tables_query = text("""
        SELECT TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_SCHEMA = DATABASE()
        AND TABLE_TYPE = 'BASE TABLE'
        """)
        tables = session.exec(tables_query).fetchall()
        
        schema_info = []
        for table_row in tables:
            table_name = table_row[0]
            # 查询表字段
            columns_query = text("""
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_KEY, COLUMN_COMMENT
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = :table_name
            ORDER BY ORDINAL_POSITION
            """)
            columns = session.exec(columns_query, params={"table_name": table_name}).fetchall()
            
            col_list = []
            for col in columns:
                nullable = "(可空)" if col[2] == 'YES' else "(必填)"
                key = "[主键]" if col[3] == 'PRI' else ("[外键]" if col[3] == 'MUL' else "")
                comment = f" - {col[4]}" if col[4] else ""
                col_list.append(f"  - {col[0]} ({col[1]}) {nullable} {key}{comment}")
            
            schema_info.append(f"表: {table_name}\n" + "\n".join(col_list))
        
        return "\n\n".join(schema_info) if schema_info else "未找到数据表"
    
    except Exception as e:
        logger.warning(f"[Analytics] 获取表结构失败: {e}")
        return "无法获取表结构"


def generate_sql_with_deepseek(question: str, table_schema: str, retry_count: int = 0) -> Optional[str]:
    """调用DeepSeek将自然语言问题转换为SQL"""
    from app.core.deepseek import call_deepseek
    from app.core.config import settings
    
    if retry_count >= 3:
        logger.warning("[Analytics] SQL重试次数超限")
        return None
    
    prompt = f"""你是一个SQL专家，请根据用户问题生成MySQL查询SQL。

## 可用数据表结构
{table_schema}

## 用户问题
{question}

## 生成 SQL 的规则
1. **仅使用上述列名**：禁止使用不存在的列。所有字段必须来自上述表结构。
2. **处理逻辑删除**：查询员工、日报、汇总、周报、客户、意向用户、潜在用户等表时，默认应添加 `deleted_at IS NULL` 条件过滤已删除记录（除非用户明确要求包含已删除记录）。
3. **避免 ONLY_FULL_GROUP_BY 错误**：当使用 `GROUP BY` 时，`SELECT` 中的非聚合列必须全部出现在 `GROUP BY` 中；`ORDER BY` 应使用聚合函数或与 `GROUP BY` 完全相同的表达式。
4. **日期格式**：日期比较使用 `DATE()` 函数或直接比较字符串 `'YYYY-MM-DD'`。
5. **聚合查询**：对于统计类问题（如人数、提交率、金额汇总），请使用适当的聚合函数（`AVG`, `COUNT`, `SUM`, `MAX`, `MIN`, `ROUND` 等），并合理使用 `GROUP BY`。
6. **处理空值**：在计算比率或平均值时，使用 `NULLIF` 避免除零错误，例如 `ROUND(COUNT(dr.id) * 100.0 / NULLIF(COUNT(e.id), 0), 2)`。
7. **表别名**：为表使用有意义的别名（如 `e` 代表 employee，`dr` 代表 daily_report，`d` 代表 department，`c` 代表 customer）。
8. **输出要求**：只输出 SQL 语句，不要包含额外解释，不要加分号。

## 示例
用户问题："统计各部门员工人数"
SQL：`SELECT d.name AS 部门, COUNT(e.id) AS 员工人数 FROM department d LEFT JOIN employee e ON d.id = e.department_id WHERE e.deleted_at IS NULL GROUP BY d.name ORDER BY 员工人数 DESC;`

用户问题："本月提交日报的员工有哪些"
SQL：`SELECT e.name AS 姓名, e.employee_no AS 工号, dr.report_date AS 日期 FROM employee e JOIN daily_report dr ON e.id = dr.employee_id WHERE DATE(dr.report_date) = CURDATE() AND e.deleted_at IS NULL AND dr.deleted_at IS NULL;`

用户问题："各项目类型客户数量和合同金额汇总"
SQL：`SELECT project_type AS 项目类型, COUNT(id) AS 客户数量, SUM(contract_amount) AS 合同总金额 FROM customer WHERE deleted_at IS NULL GROUP BY project_type;`

用户问题："本周行业周报有哪些"
SQL：`SELECT title AS 标题, week_start_date AS 开始日期, week_end_date AS 结束日期, generated_by AS 生成者 FROM weekly_industry_report WHERE deleted_at IS NULL ORDER BY week_start_date DESC;`

直接返回SQL语句:"""

    sql = call_deepseek(prompt=prompt, temperature=0.1, timeout=60)
    
    if not sql:
        return None
    
    # 清理SQL：移除可能的markdown代码块
    sql = sql.strip()
    if sql.startswith("```sql"):
        sql = sql[6:]
    if sql.startswith("```"):
        sql = sql[3:]
    if sql.endswith("```"):
        sql = sql[:-3]
    sql = sql.strip()
    
    return sql


def regenerate_sql_with_error(original_question: str, failed_sql: str, error: str, table_schema: str) -> Optional[str]:
    """SQL执行失败后，根据错误信息重新生成SQL"""
    from app.core.deepseek import call_deepseek
    
    prompt = f"""你是一个SQL专家，用户的问题无法用之前的SQL执行，请分析错误并生成正确的SQL。

## 可用数据表结构
{table_schema}

## 用户问题
{original_question}

## 之前错误的SQL
```sql
{failed_sql}
```

## 执行错误
{error}

## 生成 SQL 的规则
1. **仅使用上述列名**：禁止使用不存在的列。所有字段必须来自上述表结构。
2. **处理逻辑删除**：查询员工、日报、汇总、周报、客户、意向用户、潜在用户等表时，默认应添加 `deleted_at IS NULL` 条件过滤已删除记录。
3. **避免 ONLY_FULL_GROUP_BY 错误**：`SELECT` 中的非聚合列必须全部出现在 `GROUP BY` 中；`ORDER BY` 应使用聚合函数或与 `GROUP BY` 完全相同的表达式。
4. **日期格式**：使用 `DATE()` 函数或字符串比较 `'YYYY-MM-DD'`。
5. **聚合查询**：使用 `AVG`, `COUNT`, `SUM`, `MAX`, `MIN`, `ROUND` 等聚合函数，合理使用 `GROUP BY`。
6. **处理空值**：使用 `NULLIF` 避免除零错误。
7. **表别名**：使用有意义的别名（如 `e` 代表 employee，`dr` 代表 daily_report，`d` 代表 department）。
8. **输出要求**：只输出 SQL 语句，不要包含额外解释，不要加分号。

直接返回SQL语句:"""

    sql = call_deepseek(prompt=prompt, temperature=0.1, timeout=60)
    
    if not sql:
        return None
    
    # 清理SQL
    sql = sql.strip()
    if sql.startswith("```sql"):
        sql = sql[6:]
    if sql.startswith("```"):
        sql = sql[3:]
    if sql.endswith("```"):
        sql = sql[:-3]
    sql = sql.strip()
    
    return sql


def execute_query(session, sql: str) -> tuple[bool, any, str]:
    """
    执行SQL查询
    返回: (是否成功, 结果数据, 错误信息)
    """
    try:
        # 使用 text() 包装 SQL 语句
        result = session.exec(text(sql))
        rows = result.fetchall()
        return True, rows, ""
    except Exception as e:
        return False, None, str(e)


def analyze_data_and_build_echarts(rows: list, question: str) -> dict:
    """
    分析查询结果，选择最佳图表类型，生成ECharts配置
    """
    if not rows:
        return {
            "chart_type": "table",
            "echarts_option": {"columns": [], "data": []},
            "summary": "查询结果为空",
            "row_count": 0,
            "columns": [],
            "data_preview": []
        }
    
    # 获取列名（从第一个元组获取）
    columns = list(rows[0]._fields) if hasattr(rows[0], '_fields') else [f"col_{i}" for i in range(len(rows[0]))]
    
    # 转换为列表数据
    data = [list(row) for row in rows]
    
    # 分析数据特征
    numeric_cols = []  # 数值列
    category_cols = []  # 分类列
    date_col = None    # 日期列
    
    for i, col in enumerate(columns):
        col_lower = col.lower()
        if any(kw in col_lower for kw in ['金额', '数量', '金额', 'sum', 'count', 'avg', 'total', 'amount', 'num']):
            numeric_cols.append((i, col))
        elif any(kw in col_lower for kw in ['日期', 'date', '时间', 'time']):
            date_col = (i, col)
        else:
            category_cols.append((i, col))
    
    # 根据数据结构选择图表
    if len(numeric_cols) == 1 and len(category_cols) >= 1:
        # 典型的分类对比数据 → 柱状图
        chart_type = "bar"
        x_data = [str(row[category_cols[0][0]]) for row in data]
        y_data = [float(row[numeric_cols[0][0]] or 0) for row in data]
        
        option = {
            "tooltip": {"trigger": "axis"},
            "xAxis": {
                "type": "category",
                "data": x_data,
                "axisLabel": {"rotate": 30 if len(x_data) > 5 else 0}
            },
            "yAxis": {"type": "value", "name": numeric_cols[0][1]},
            "series": [{
                "type": "bar",
                "data": y_data,
                "itemStyle": {"color": "#5470c6"}
            }]
        }
        summary = f"展示了{len(data)}个分类的{numeric_cols[0][1]}对比"
        
    elif len(numeric_cols) >= 2 and date_col:
        # 时间趋势数据 → 折线图
        chart_type = "line"
        x_data = [str(row[date_col[0]]) for row in data]
        series_list = []
        for idx, (col_idx, col_name) in enumerate(numeric_cols[:3]):  # 最多3条线
            series_list.append({
                "name": col_name,
                "type": "line",
                "data": [float(row[col_idx] or 0) for row in data],
                "smooth": True
            })
        
        option = {
            "tooltip": {"trigger": "axis"},
            "legend": {"data": [s["name"] for s in series_list]},
            "xAxis": {"type": "category", "data": x_data},
            "yAxis": {"type": "value"},
            "series": series_list
        }
        summary = f"展示了{len(data)}个时间点的趋势变化"
        
    elif len(numeric_cols) == 1 and len(category_cols) == 0:
        # 简单数值 → 数字卡片（用表格展示）
        chart_type = "table"
        option = {
            "columns": columns,
            "data": data
        }
        summary = f"查询结果: {numeric_cols[0][1]} = {data[0][0] if data else 'N/A'}"
        
    elif len(numeric_cols) == 1:
        # 分类占比 → 饼图
        chart_type = "pie"
        pie_data = [{"name": str(row[category_cols[0][0]]), "value": float(row[numeric_cols[0][0]] or 0)} for row in data]
        
        option = {
            "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
            "legend": {"bottom": 10, "left": "center"},
            "series": [{
                "type": "pie",
                "radius": "60%",
                "data": pie_data,
                "emphasis": {"itemStyle": {"shadowBlur": 10, "shadowOffsetX": 0, "shadowColor": "rgba(0, 0, 0, 0.5)"}}
            }]
        }
        summary = f"展示了{len(data)}个分类的占比分布"
        
    else:
        # 默认用表格
        chart_type = "table"
        option = {
            "columns": columns,
            "data": data[:100]  # 限制100条
        }
        summary = f"查询结果共{len(data)}条数据"
    
    return {
        "chart_type": chart_type,
        "echarts_option": option,
        "summary": summary,
        "row_count": len(data),
        "columns": columns,
        "data_preview": data[:10]  # 预览前10条
    }


def analyze_question(question: str, table_hint: Optional[str] = None) -> dict:
    """
    主函数：分析用户问题，返回SQL和ECharts配置
    """
    from sqlmodel import Session
    from app.core.db import engine
    from app.core.deepseek import call_deepseek
    
    logger.info(f"[Analytics] 分析问题: {question}")
    
    try:
        with Session(engine) as session:
            # 1. 获取表结构
            table_schema = parse_table_structure(session)
            
            # 2. 生成SQL（支持重试）
            sql = None
            last_error = ""
            
            for retry in range(3):
                if retry == 0:
                    sql = generate_sql_with_deepseek(question, table_schema)
                else:
                    sql = regenerate_sql_with_error(question, sql or "", last_error, table_schema)
                
                if not sql:
                    break
                
                # 验证SQL
                is_valid, err_msg = validate_sql(sql)
                if not is_valid:
                    last_error = err_msg
                    logger.warning(f"[Analytics] SQL验证失败: {err_msg}, 尝试重试...")
                    continue
                
                # 执行SQL
                success, rows, exec_error = execute_query(session, sql)
                
                if success:
                    break
                
                last_error = exec_error
                logger.warning(f"[Analytics] SQL执行失败: {exec_error}, 尝试重试...")
            
            if not sql or sql == "None":
                return {
                    "success": False,
                    "error": "无法生成有效的SQL语句"
                }
            
            if not success:
                return {
                    "success": False,
                    "sql": sql,
                    "error": f"SQL执行失败: {exec_error}",
                    "hint": "请尝试换一种方式描述问题"
                }
            
            # 3. 分析数据并生成ECharts
            analysis = analyze_data_and_build_echarts(rows, question)
            
            # 4. 生成数据总结
            summary_prompt = f"""根据以下数据和分析结果，用简洁的语言总结要点（100字以内）:

问题: {question}
数据摘要: {analysis['summary']}
数据量: {analysis['row_count']}条

直接返回总结:"""

            summary = call_deepseek(prompt=summary_prompt, temperature=0.3, timeout=30)
            
            # 生成 ECharts HTML（用于 Dify 直接渲染）
            import time
            chart_id = f"echarts_{int(time.time() * 1000)}"
            echarts_option_json = json.dumps(analysis["echarts_option"], ensure_ascii=False)
            chart_html = f'''<div id="{chart_id}" style="width: 100%; height: 400px;"></div>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
<script>
(function() {{
    var chart = echarts.init(document.getElementById('{chart_id}'));
    chart.setOption({echarts_option_json});
}})();
</script>'''
            
            return {
                "success": True,
                "sql": sql,
                "chart_type": analysis["chart_type"],
                "echarts_option": analysis["echarts_option"],
                "chart_html": chart_html,
                "summary": summary or analysis["summary"],
                "row_count": analysis["row_count"],
                "columns": analysis["columns"],
                "data_preview": analysis["data_preview"]
            }
            
    except Exception as e:
        logger.error(f"[Analytics] 分析失败: {e}")
        return {
            "success": False,
            "error": str(e)
        }
