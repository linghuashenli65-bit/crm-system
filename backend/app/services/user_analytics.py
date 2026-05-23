"""用户数据分析服务 - 自然语言转SQL（仅限客户相关表）"""

import json
import re
from typing import Optional
from sqlalchemy import text
from app.core.logging_config import logger

# 允许用户查询的表
ALLOWED_TABLES = [
    "customer",          # 客户表
    "intended_user",     # 意向用户表
    "potential_user",    # 潜在用户表
    "employee",          # 员工表
    "department",        # 部门表
    "daily_report",      # 日报表
    "report_summary",    # 汇总表
    "weekly_industry_report",  # 周报表
]


def validate_sql(sql: str) -> tuple[bool, str]:
    """
    验证SQL语句，只允许SELECT语句，且只能查询允许的表。
    返回: (是否有效, 错误信息)
    """
    sql = sql.strip()
    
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
        pattern = r'\b' + keyword + r'\b'
        if re.search(pattern, sql_upper):
            return False, f"禁止使用: {keyword}"
    
    # 检查是否以SELECT开头
    if not re.match(r'^\s*SELECT', sql_upper, re.IGNORECASE):
        return False, "只允许SELECT语句"
    
    # 去除末尾分号
    sql = sql.rstrip(';')
    
    # 检查是否只查询允许的表
    sql_for_check = sql_upper.replace(' ', '').replace('\n', '')
    for table in ["INFORMATION_SCHEMA", "mysql", "sys", "performance_schema"]:
        if table.lower() in sql_for_check.lower():
            return False, f"禁止查询系统表: {table}"
    
    return True, ""


def get_customer_table_schema() -> str:
    """获取客户相关表的结构信息"""
    return """## 可用数据表（仅限以下表）

### 1. customer（客户表）
- id (INT, 主键)
- customer_no (VARCHAR) - 客户编号
- name (VARCHAR) - 客户名称
- contact_info (VARCHAR) - 联系方式
- responsible_emp_id (INT) - 对接员工ID
- responsible_emp_name (VARCHAR) - 对接员工姓名
- project_type (VARCHAR) - 项目类型（singapore:新加坡, germany:德国）
- contract_date (DATE) - 合同日期
- contract_amount (DECIMAL) - 合同金额
- status (VARCHAR) - 状态（active:活跃, converted:已转化, lost:已流失）
- deleted_at (DATETIME) - 软删除时间

### 2. intended_user（意向用户表）
- id (INT, 主键)
- name (VARCHAR) - 姓名
- contact_info (VARCHAR) - 联系方式
- responsible_emp_id (INT) - 对接员工ID
- responsible_emp_name (VARCHAR) - 对接员工姓名
- project_type (VARCHAR) - 项目类型
- intention_level (VARCHAR) - 意向等级（high:高, medium:中, low:低）
- intention_desc (TEXT) - 跟进记录
- status (VARCHAR) - 状态
- deleted_at (DATETIME) - 软删除时间

### 3. potential_user（潜在用户表）
- id (INT, 主键)
- name (VARCHAR) - 姓名
- contact_info (VARCHAR) - 联系方式
- source_content (TEXT) - 用户信息（包含年龄、学历、工作等）
- matched_project (VARCHAR) - 匹配项目
- potential_score (INT) - 研判分数
- is_potential (BOOLEAN) - 是否符合画像
- created_at (DATETIME) - 创建时间
- deleted_at (DATETIME) - 软删除时间

### 4. employee（员工表）
- id (INT, 主键)
- employee_no (VARCHAR) - 工号
- name (VARCHAR) - 姓名
- email (VARCHAR) - 邮箱
- department_id (INT) - 部门ID
- deleted_at (DATETIME) - 软删除时间

### 5. department（部门表）
- id (INT, 主键)
- name (VARCHAR) - 部门名称
- deleted_at (DATETIME) - 软删除时间

### 6. daily_report（日报表）
- id (INT, 主键)
- employee_id (INT) - 员工ID
- report_date (DATE) - 报表日期
- content (TEXT) - 日报内容
- created_at (DATETIME) - 创建时间
- deleted_at (DATETIME) - 软删除时间

### 7. report_summary（日报汇总表）
- id (INT, 主键)
- summary_date (DATE) - 汇总日期
- summary_content (TEXT) - 汇总内容
- sent_to_leader (BOOLEAN) - 是否已发送
- sent_at (DATETIME) - 发送时间
- created_by (VARCHAR) - 创建人
- created_at (DATETIME) - 创建时间
"""


def generate_sql_with_deepseek(question: str, current_user: dict = None, retry_count: int = 0) -> Optional[str]:
    """调用DeepSeek将自然语言问题转换为SQL"""
    from app.core.deepseek import call_deepseek
    
    if retry_count >= 3:
        logger.warning("[UserAnalytics] SQL重试次数超限")
        return None
    
    # 构建用户上下文
    user_context = ""
    if current_user:
        user_context = f"""
## 当前登录用户信息
- 用户姓名: {current_user.get('name', '')}
- 用户邮箱: {current_user.get('email', '')}
- 员工工号: {current_user.get('employee_no', '')}
- 员工ID: {current_user.get('employee_id', '')}

**重要**: 当用户问题中提到"我"、"我的"、"自己"时，需要根据上述用户信息生成SQL，使用对应的员工工号或姓名来查询相关数据。禁止使用'当前用户'、'当前登录用户'等占位符，必须使用具体的员工工号或姓名值。
"""
    
    prompt = f"""你是一个SQL专家，请根据用户问题生成MySQL查询SQL。

## 用户问题
{question}
{user_context}
{get_customer_table_schema()}

## 生成 SQL 的规则
1. **仅使用上述列名**：禁止使用不存在的列。
2. **处理逻辑删除**：查询时默认添加 `deleted_at IS NULL` 条件过滤已删除记录。
3. **避免 ONLY_FULL_GROUP_BY 错误**：`SELECT` 中的非聚合列必须全部出现在 `GROUP BY` 中。
4. **日期格式**：使用 `DATE()` 函数或字符串比较 `'YYYY-MM-DD'`。
5. **聚合查询**：使用 `AVG`, `COUNT`, `SUM`, `MAX`, `MIN`, `ROUND` 等聚合函数。
6. **处理空值**：使用 `NULLIF` 避免除零错误。
7. **表别名**：使用有意义的别名（如 `c` 代表 customer，`i` 代表 intended_user，`p` 代表 potential_user，`e` 代表 employee，`d` 代表 department，`dr` 代表 daily_report）。
8. **输出要求**：只输出 SQL 语句，不要包含额外解释，不要加分号。

## 示例
用户问题："统计各项目类型客户数量和合同金额"
SQL：`SELECT project_type AS 项目类型, COUNT(id) AS 客户数量, SUM(contract_amount) AS 合同总金额 FROM customer WHERE deleted_at IS NULL GROUP BY project_type`

用户问题："查看所有客户列表"
SQL：`SELECT customer_no AS 客户编号, name AS 客户名称, contact_info AS 联系方式, project_type AS 项目类型, contract_amount AS 合同金额, status AS 状态 FROM customer WHERE deleted_at IS NULL ORDER BY created_at DESC`

用户问题："高意向用户有哪些"
SQL：`SELECT name AS 姓名, contact_info AS 联系方式, intention_level AS 意向等级, intention_desc AS 跟进记录 FROM intended_user WHERE deleted_at IS NULL AND intention_level = 'high'`

用户问题："潜在用户按分数排名"
SQL：`SELECT name AS 姓名, contact_info AS 联系方式, potential_score AS 研判分数, is_potential AS 是否符合画像 FROM potential_user WHERE deleted_at IS NULL ORDER BY potential_score DESC`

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


def regenerate_sql_with_error(original_question: str, failed_sql: str, error: str, current_user: dict = None) -> Optional[str]:
    """SQL执行失败后，根据错误信息重新生成SQL"""
    from app.core.deepseek import call_deepseek
    
    # 构建用户上下文
    user_context = ""
    if current_user:
        user_context = f"""
## 当前登录用户信息
- 用户姓名: {current_user.get('name', '')}
- 用户邮箱: {current_user.get('email', '')}
- 员工工号: {current_user.get('employee_no', '')}
- 员工ID: {current_user.get('employee_id', '')}

**重要**: 当用户问题中提到"我"、"我的"、"自己"时，必须使用具体的员工工号或姓名，禁止使用占位符。
"""
    
    prompt = f"""你是一个SQL专家，用户的问题无法用之前的SQL执行，请分析错误并生成正确的SQL。

## 用户问题
{original_question}
{user_context}
## 之前错误的SQL
```sql
{failed_sql}
```

## 执行错误
{error}

{get_customer_table_schema()}

## 生成 SQL 的规则
1. **仅使用上述列名**：禁止使用不存在的列。
2. **处理逻辑删除**：查询时默认添加 `deleted_at IS NULL` 条件。
3. **避免 ONLY_FULL_GROUP_BY 错误**：`SELECT` 中的非聚合列必须全部出现在 `GROUP BY` 中。
4. **日期格式**：使用 `DATE()` 函数或字符串比较。
5. **聚合查询**：使用 `AVG`, `COUNT`, `SUM`, `MAX`, `MIN`, `ROUND` 等聚合函数。
6. **表别名**：使用有意义的别名。
7. **输出要求**：只输出 SQL 语句，不要包含额外解释，不要加分号。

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
    """执行SQL查询"""
    try:
        result = session.exec(text(sql))
        rows = result.fetchall()
        return True, rows, ""
    except Exception as e:
        return False, None, str(e)


def query_as_text(rows: list) -> str:
    """将查询结果转换为易读的文本格式"""
    if not rows:
        return "查询结果为空"
    
    columns = list(rows[0]._fields) if hasattr(rows[0], '_fields') else [f"col_{i}" for i in range(len(rows[0]))]
    
    # 计算每列最大宽度
    widths = [len(str(col)) for col in columns]
    for row in rows:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], len(str(val)))
    
    # 构建表格
    header = " | ".join(str(col).ljust(widths[i]) for i, col in enumerate(columns))
    separator = "-+-".join("-" * w for w in widths)
    
    lines = [header, separator]
    for row in rows:
        lines.append(" | ".join(str(val).ljust(widths[i]) for i, val in enumerate(row)))
    
    return "\n".join(lines)


def serialize_value(val) -> str:
    """序列化值，处理 datetime 等特殊类型"""
    if val is None:
        return ""
    if hasattr(val, 'isoformat'):  # datetime, date 等
        return val.isoformat()
    return str(val)


def serialize_row(row) -> list:
    """序列化行数据"""
    return [serialize_value(val) for val in row]


def analyze_customer_question(question: str, current_user: dict = None) -> dict:
    """
    用户查询接口：分析用户问题，返回SQL结果
    """
    from sqlmodel import Session
    from app.core.db import engine
    from app.core.deepseek import call_deepseek
    
    logger.info(f"[UserAnalytics] 分析问题: {question}")
    
    try:
        with Session(engine) as session:
            # 生成SQL（支持重试）
            sql = None
            last_error = ""
            success = False
            exec_error = ""
            
            for retry in range(3):
                if retry == 0:
                    sql = generate_sql_with_deepseek(question, current_user)
                else:
                    sql = regenerate_sql_with_error(question, sql or "", last_error, current_user)
                
                if not sql:
                    break
                
                # 验证SQL
                is_valid, err_msg = validate_sql(sql)
                if not is_valid:
                    last_error = err_msg
                    logger.warning(f"[UserAnalytics] SQL验证失败: {err_msg}")
                    continue
                
                # 执行SQL
                success, rows, exec_error = execute_query(session, sql)
                
                if success:
                    break
                
                last_error = exec_error
                logger.warning(f"[UserAnalytics] SQL执行失败: {exec_error}")
            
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
                    "hint": "请换一种方式描述问题"
                }
            
            # 转换为文本格式
            result_text = query_as_text(list(rows))
            
            # 生成总结
            summary_prompt = f"""根据以下数据，用简洁的语言总结要点（50字以内）:
问题: {question}
数据: {result_text[:500]}
直接返回总结:"""

            summary = call_deepseek(prompt=summary_prompt, temperature=0.3, timeout=30)
            
            # 获取列名和预览数据（处理空结果情况）
            columns = list(rows[0]._fields) if rows and hasattr(rows[0], '_fields') else []
            data_preview = [serialize_row(row) for row in (rows[:10] if rows else [])]
            
            return {
                "success": True,
                "sql": sql,
                "result": result_text,
                "summary": summary or f"查询返回{len(rows)}条结果",
                "row_count": len(rows),
                "columns": columns,
                "data_preview": data_preview
            }
            
    except Exception as e:
        logger.error(f"[UserAnalytics] 分析失败: {e}")
        return {
            "success": False,
            "error": str(e)
        }
