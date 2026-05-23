"""使用 LLM 将自然语言转换为 SQL 查询"""

import re
from typing import Optional

from app.core.deepseek import call_deepseek_messages
from app.core.logging_config import logger

# 数据库表结构定义（用于构建提示词）
DATABASE_SCHEMA = """
## 数据库表结构

### 1. department (部门表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| parent_id | int | 父部门ID，外键 |
| name | varchar(100) | 部门名称 |
| level | int | 层级 |
| leader_id | int | 部门负责人ID，外键 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |
| deleted_at | datetime | 软删除时间 |

### 2. employee (员工表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| employee_no | varchar(32) | 员工编号，唯一 |
| name | varchar(50) | 员工姓名 |
| department_id | int | 部门ID，外键 |
| position | varchar(50) | 职位 |
| phone | varchar(20) | 电话 |
| email | varchar(100) | 邮箱 |
| hire_date | date | 入职日期 |
| status | int | 状态：1-在职，2-离职，3-试用 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |
| deleted_at | datetime | 软删除时间 |

### 3. potential_user (潜在客户表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| name | varchar(50) | 客户姓名 |
| contact_info | varchar(100) | 联系方式 |
| source_content | text | 来源内容 |
| is_potential | bool | 是否潜在客户 |
| potential_score | float | 潜力评分 |
| judgment_rule | varchar(200) | 判断规则 |
| matched_project | varchar(20) | 匹配项目：singapore/germany/none |
| match_score | int | 匹配分数 |
| match_reason | text | 匹配原因 |
| judgment_time | datetime | 判断时间 |
| created_by | int | 创建人ID |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |
| deleted_at | datetime | 软删除时间 |

### 4. intended_user (意向客户表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| potential_user_id | int | 潜在客户ID，外键 |
| name | varchar(50) | 客户姓名 |
| contact_info | varchar(100) | 联系方式 |
| responsible_emp_id | int | 负责员工ID，外键 |
| project_type | varchar(20) | 项目类型：singapore/germany |
| intention_level | varchar(10) | 意向等级：high/medium/low |
| intention_desc | text | 意向描述 |
| status | varchar(20) | 状态：active/converted/lost |
| converted_customer_id | int | 转化客户ID |
| next_followup_date | date | 下次跟进日期 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |
| deleted_at | datetime | 软删除时间 |

### 5. customer (成交客户表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| customer_no | varchar(32) | 客户编号，唯一 |
| name | varchar(50) | 客户姓名 |
| contact_info | varchar(100) | 联系方式 |
| intended_user_id | int | 意向客户ID，外键 |
| responsible_emp_id | int | 负责员工ID，外键 |
| project_type | varchar(20) | 项目类型：singapore/germany |
| contract_date | date | 签约日期 |
| contract_amount | float | 合同金额 |
| status | varchar(20) | 状态：active/ended |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |
| deleted_at | datetime | 软删除时间 |

### 6. user (系统用户表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| email | varchar(100) | 邮箱，唯一 |
| full_name | varchar(50) | 姓名 |
| hashed_password | varchar(255) | 密码哈希 |
| is_active | bool | 是否激活 |
| is_superuser | bool | 是否超级管理员 |
| user_type | varchar(20) | 用户类型：admin/employee/customer |
| daily_email_time | varchar(10) | 日报邮件时间 |
| weekly_email_time | varchar(10) | 周报邮件时间 |
| employee_no | varchar(32) | 员工编号 |
| customer_no | varchar(32) | 客户编号 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |
| deleted_at | datetime | 软删除时间 |

### 7. daily_report (日报表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| employee_id | int | 员工ID，外键 |
| report_date | date | 报告日期 |
| content | text | 日报内容 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |
| deleted_at | datetime | 软删除时间 |

### 8. daily_summary_log (日报汇总日志表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| summary_date | date | 汇总日期 |
| summary_content | text | 汇总内容 |
| sent_to_leader | bool | 是否已发送 |
| sent_at | datetime | 发送时间 |
| created_by | varchar(50) | 创建人 |
| created_at | datetime | 创建时间 |
| deleted_at | datetime | 软删除时间 |

### 9. weekly_industry_report (行业周报表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| week_start_date | date | 周开始日期 |
| week_end_date | date | 周结束日期 |
| title | varchar(200) | 标题 |
| content | text | 内容 |
| policy_updates | text | 政策更新 |
| capital_movements | text | 资本动态 |
| major_events | text | 重大事件 |
| risks_challenges | text | 风险挑战 |
| opportunities_trends | text | 机会趋势 |
| sent_to_leader | bool | 是否已发送 |
| sent_at | datetime | 发送时间 |
| generated_by | varchar(50) | 生成人 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |
| deleted_at | datetime | 软删除时间 |

### 10. email_verification (邮箱验证表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| email | varchar(255) | 邮箱 |
| code | varchar(10) | 验证码 |
| purpose | varchar(20) | 用途：register/login/reset_password |
| expires_at | datetime | 过期时间 |
| verified | bool | 是否已验证 |
| created_at | datetime | 创建时间 |

### 11. captcha_verification (图形验证码表)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| key | varchar(50) | 验证码标识 |
| code | varchar(10) | 验证码内容 |
| expires_at | datetime | 过期时间 |
| used | bool | 是否已使用 |
| created_at | datetime | 创建时间 |
"""


SYSTEM_PROMPT = f"""你是一个专业的 MySQL SQL 查询生成专家。

{DATABASE_SCHEMA}

## 重要规则：

1. **只生成 SELECT 查询**：绝对不能生成 INSERT、UPDATE、DELETE 等危险操作
2. **只查询数据**：只返回用户请求的数据，不要添加任何解释或注释
3. **表名使用实际表名**：如 department, employee, potential_user, intended_user, customer, user, daily_report 等
4. **排除软删除**：在 WHERE 条件中添加 `deleted_at IS NULL` 来排除已删除的记录
5. **日期格式**：MySQL 日期格式为 'YYYY-MM-DD'，如 '2024-01-15'
6. **返回格式**：只返回 SQL 语句本身，不要任何其他内容
7. **限制条数**：默认添加 LIMIT 100 限制结果数量

## 查询示例：

用户: "查看所有在职员工"
SQL: SELECT * FROM employee WHERE status = 1 AND deleted_at IS NULL LIMIT 100

用户: "查找名称包含'张'的客户"
SQL: SELECT * FROM customer WHERE name LIKE '%张%' AND deleted_at IS NULL LIMIT 100

用户: "查看本月签约的客户"
SQL: SELECT c.*, e.name as responsible_emp_name FROM customer c LEFT JOIN employee e ON c.responsible_emp_id = e.id WHERE c.contract_date >= DATE_FORMAT(NOW(), '%Y-%m-01') AND c.deleted_at IS NULL LIMIT 100

用户: "统计各部门员工数量"
SQL: SELECT d.name as department_name, COUNT(e.id) as employee_count FROM department d LEFT JOIN employee e ON d.id = e.department_id WHERE d.deleted_at IS NULL AND (e.deleted_at IS NULL OR e.deleted_at IS NOT NULL) GROUP BY d.id, d.name

请根据用户的自然语言查询生成对应的 SQL 语句。
"""


def nl_to_sql(natural_language_query: str) -> Optional[str]:
    """
    将自然语言查询转换为 SQL 语句
    返回生成的 SQL 语句
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": natural_language_query},
    ]

    result = call_deepseek_messages(messages, temperature=0, max_tokens=500)
    if not result:
        return None

    # 清理返回结果，提取 SQL 语句
    sql = extract_sql(result)
    return sql


def extract_sql(content: str) -> Optional[str]:
    """
    从 LLM 返回内容中提取 SQL 语句
    """
    # 移除 markdown 代码块标记
    content = content.strip()

    # 检查是否有代码块
    if "```" in content:
        # 提取代码块内容
        match = re.search(r"```(?:\w+)?\s*\n?(.*?)\n?```", content, re.DOTALL)
        if match:
            sql = match.group(1).strip()
        else:
            sql = content
    else:
        sql = content

    # 验证是否看起来像 SQL 语句
    sql_upper = sql.upper().strip()
    if not sql_upper.startswith("SELECT"):
        logger.warning(f"[SQL Extract] 提取的语句不是 SELECT 查询: {sql[:100]}")
        return None

    return sql


def validate_sql(sql: str) -> bool:
    """
    验证 SQL 语句的安全性
    只允许 SELECT 查询
    """
    sql_upper = sql.upper().strip()

    # 检查是否只包含 SELECT
    dangerous_keywords = ["INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE", "ALTER", "CREATE", "GRANT", "REVOKE"]
    for keyword in dangerous_keywords:
        if keyword in sql_upper:
            logger.warning(f"[SQL Validate] 发现危险关键字: {keyword}")
            return False

    return True
