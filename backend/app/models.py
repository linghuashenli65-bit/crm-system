from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel
from sqlmodel import Field, SQLModel


# =============================================
# 认证相关 Schema
# =============================================
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class Message(BaseModel):
    message: str


# =============================================
# 1. 部门表 (department)
# =============================================
class DepartmentBase(SQLModel):
    parent_id: Optional[int] = Field(default=None, foreign_key="department.id")
    name: str = Field(max_length=100)
    level: int = Field(default=0)
    leader_id: Optional[int] = Field(default=None, foreign_key="employee.id")


class Department(DepartmentBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
    deleted_at: Optional[datetime] = Field(default=None)


# =============================================
# 2. 员工表 (employee)
# =============================================
class EmployeeBase(SQLModel):
    employee_no: str = Field(max_length=32, unique=True)
    name: str = Field(max_length=50)
    department_id: int = Field(foreign_key="department.id")
    position: str = Field(max_length=50)
    phone: Optional[str] = Field(default=None, max_length=20)
    email: Optional[str] = Field(default=None, max_length=100)
    hire_date: Optional[date] = Field(default=None)
    status: int = Field(default=1)  # 1-在职，2-离职，3-试用


class Employee(EmployeeBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
    deleted_at: Optional[datetime] = Field(default=None)


# =============================================
# 3. 潜在用户表 (potential_user)
# =============================================
class PotentialUserBase(SQLModel):
    name: str = Field(max_length=50)
    contact_info: Optional[str] = Field(default=None, max_length=100)
    source_content: Optional[str] = Field(default=None)
    is_potential: bool = Field(default=False)
    potential_score: Optional[float] = Field(default=None)
    judgment_rule: Optional[str] = Field(default=None, max_length=200)
    matched_project: str = Field(default="none", max_length=20)  # singapore, germany, none
    match_score: Optional[int] = Field(default=None)
    match_reason: Optional[str] = Field(default=None)
    judgment_time: datetime
    created_by: Optional[int] = Field(default=None, foreign_key="employee.id")


class PotentialUser(PotentialUserBase, table=True):
    __tablename__ = "potential_user"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
    deleted_at: Optional[datetime] = Field(default=None)


# =============================================
# 4. 意向用户表 (intended_user)
# =============================================
class IntendedUserBase(SQLModel):
    potential_user_id: Optional[int] = Field(default=None, foreign_key="potential_user.id")
    name: str = Field(max_length=50)
    contact_info: str = Field(max_length=100)
    responsible_emp_id: int = Field(foreign_key="employee.id")
    project_type: Optional[str] = Field(default=None, max_length=20)  # singapore, germany
    intention_level: str = Field(default="medium", max_length=10)  # high, medium, low
    intention_desc: Optional[str] = Field(default=None)
    status: str = Field(default="active", max_length=20)  # active, converted, lost
    converted_customer_id: Optional[int] = Field(default=None)
    next_followup_date: Optional[date] = Field(default=None)


class IntendedUser(IntendedUserBase, table=True):
    __tablename__ = "intended_user"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
    deleted_at: Optional[datetime] = Field(default=None)


# =============================================
# 5. 客户表 (customer)
# =============================================
class CustomerBase(SQLModel):
    customer_no: str = Field(max_length=32, unique=True)
    name: str = Field(max_length=50)
    contact_info: str = Field(max_length=100)
    intended_user_id: Optional[int] = Field(default=None, foreign_key="intended_user.id")
    responsible_emp_id: int = Field(foreign_key="employee.id")
    project_type: Optional[str] = Field(default=None, max_length=20)  # singapore, germany
    contract_date: date
    contract_amount: Optional[float] = Field(default=None)
    status: str = Field(default="active", max_length=20)  # active, ended


class Customer(CustomerBase, table=True):
    __tablename__ = "customer"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
    deleted_at: Optional[datetime] = Field(default=None)


# =============================================
# 6. 用户认证表 (user) - 使用fastapi模板结构
# =============================================
class SystemUserBase(SQLModel):
    email: str = Field(max_length=100, unique=True)
    full_name: Optional[str] = Field(default=None, max_length=50)
    is_active: bool = Field(default=True)
    is_superuser: bool = Field(default=False)
    user_type: str = Field(default="employee", max_length=20)  # admin/employee/customer
    daily_email_time: str = Field(default="09:00", max_length=10)  # 每天发送日报汇总邮件的时间
    weekly_email_time: str = Field(default="09:00", max_length=10)  # 每周发送行业周报邮件的时间


class SystemUser(SystemUserBase, table=True):
    __tablename__ = "user"  # 映射到数据库中的 user 表
    id: Optional[int] = Field(default=None, primary_key=True)
    hashed_password: str = Field(max_length=255)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
    deleted_at: Optional[datetime] = Field(default=None)
    employee_no: Optional[str] = Field(default=None, max_length=32)  # 存储员工编号
    customer_no: Optional[str] = Field(default=None, max_length=32)  # 存储客户编号


# =============================================
# 7. 工作日报表 (daily_report)
# =============================================
class DailyReportBase(SQLModel):
    employee_id: int = Field(foreign_key="employee.id")
    report_date: date
    content: str


class DailyReport(DailyReportBase, table=True):
    __tablename__ = "daily_report"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
    deleted_at: Optional[datetime] = Field(default=None)


# =============================================
# 8. 日报总结历史表 (daily_summary_log)
# =============================================
class DailySummaryLogBase(SQLModel):
    summary_date: date
    summary_content: str
    sent_to_leader: bool = Field(default=False)
    sent_at: Optional[datetime] = Field(default=None)
    created_by: str = Field(default="system", max_length=50)


class DailySummaryLog(DailySummaryLogBase, table=True):
    __tablename__ = "daily_summary_log"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
    deleted_at: Optional[datetime] = Field(default=None)


# =============================================
# 9. 行业周报表 (weekly_industry_report)
# =============================================
class WeeklyIndustryReportBase(SQLModel):
    week_start_date: date
    week_end_date: date
    title: Optional[str] = Field(default=None, max_length=200)
    content: str
    policy_updates: Optional[str] = Field(default=None)
    capital_movements: Optional[str] = Field(default=None)
    major_events: Optional[str] = Field(default=None)
    risks_challenges: Optional[str] = Field(default=None)
    opportunities_trends: Optional[str] = Field(default=None)
    sent_to_leader: bool = Field(default=False)
    sent_at: Optional[datetime] = Field(default=None)
    generated_by: str = Field(default="system", max_length=50)


class WeeklyIndustryReport(WeeklyIndustryReportBase, table=True):
    __tablename__ = "weekly_industry_report"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
    deleted_at: Optional[datetime] = Field(default=None)


# =============================================
# 10. 系统配置表 (system_config) - 邮件发送配置
# =============================================
# =============================================
# 11. 用户邮件配置（扩展 user 表）
# =============================================
# 注意：邮件发送时间已添加到 SystemUser 表中
# daily_email_time: 每天发送日报汇总邮件的时间（格式：HH:MM）
# weekly_email_time: 每周发送行业周报邮件的时间（格式：HH:MM）

# =============================================
# 12. 邮箱验证码表 (email_verification)
# =============================================
class EmailVerificationBase(SQLModel):
    email: str = Field(max_length=255)
    code: str = Field(max_length=10)
    purpose: str = Field(max_length=20)  # register, login, reset_password
    expires_at: datetime
    verified: bool = Field(default=False)


class EmailVerification(EmailVerificationBase, table=True):
    __tablename__ = "email_verification"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)


# =============================================
# 13. 图片验证码表 (captcha_verification)
# =============================================
class CaptchaVerificationBase(SQLModel):
    key: str = Field(max_length=50)  # 验证码唯一标识
    code: str = Field(max_length=10)  # 验证码内容（4位）
    expires_at: datetime
    used: bool = Field(default=False)


class CaptchaVerification(CaptchaVerificationBase, table=True):
    __tablename__ = "captcha_verification"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
