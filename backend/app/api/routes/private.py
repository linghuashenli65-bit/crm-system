from typing import Any, Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text
from sqlmodel import Session, select, func

from app.api.deps import SessionDep, get_current_active_superuser
from app import crud
from app.core.security import get_password_hash
from app.core.response import success_response, list_response

router = APIRouter(tags=["private"], prefix="/private")

# 支持查询的表映射
TABLE_MODEL_MAP = {
    "department": "app.models.Department",
    "employee": "app.models.Employee",
    "potential_user": "app.models.PotentialUser",
    "intended_user": "app.models.IntendedUser",
    "customer": "app.models.Customer",
    "user": "app.models.SystemUser",
    "daily_report": "app.models.DailyReport",
    "daily_summary_log": "app.models.DailySummaryLog",
    "weekly_industry_report": "app.models.WeeklyIndustryReport",
    "email_verification": "app.models.EmailVerification",
    "captcha_verification": "app.models.CaptchaVerification",
}

# 表中文名称映射
TABLE_NAME_MAP = {
    "department": "部门",
    "employee": "员工",
    "potential_user": "潜在客户",
    "intended_user": "意向客户",
    "customer": "成交客户",
    "user": "系统用户",
    "daily_report": "日报",
    "daily_summary_log": "日报汇总日志",
    "weekly_industry_report": "行业周报",
    "email_verification": "邮箱验证",
    "captcha_verification": "图形验证码",
}


def serialize_value(value: Any) -> Any:
    """序列化单个值，处理 datetime 对象"""
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def serialize_row(row) -> dict:
    """序列化一行数据"""
    result = {}
    for key, value in row.__dict__.items():
        if not key.startswith('_'):
            result[key] = serialize_value(value)
    return result


@router.get("/tables")
def list_tables(current_user: Any = Depends(get_current_active_superuser)) -> Any:
    """获取所有可查询的表列表（管理员专用）"""
    tables = []
    for table_name, model_path in TABLE_MODEL_MAP.items():
        tables.append({
            "name": table_name,
            "display_name": TABLE_NAME_MAP.get(table_name, table_name),
            "model": model_path
        })
    return success_response(data=tables, message="获取成功")


@router.get("/query/{table_name}")
def query_table(
    table_name: str,
    session: SessionDep,
    current_user: Any = Depends(get_current_active_superuser),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
    search: Optional[str] = Query(default=None, description="搜索关键词（会搜索所有文本字段）"),
) -> Any:
    """
    通用数据查询接口（管理员专用）
    支持分页和关键词搜索
    """
    if table_name not in TABLE_MODEL_MAP:
        raise HTTPException(status_code=400, detail=f"不支持的表名: {table_name}")

    model_path = TABLE_MODEL_MAP[table_name]
    model_class = _get_model_class(model_path)

    # 基础查询，排除软删除（deleted_at 不为 NULL）
    if hasattr(model_class, 'deleted_at'):
        count_query = select(func.count()).select_from(model_class).where(model_class.deleted_at == None)
        data_query = select(model_class).where(model_class.deleted_at == None)
    else:
        count_query = select(func.count()).select_from(model_class)
        data_query = select(model_class)

    # 如果有搜索关键词，添加模糊搜索
    if search and hasattr(model_class, '__table__'):
        search_pattern = f"%{search}%"
        search_conditions = []
        for column in model_class.__table__.columns:
            column_type = str(column.type)
            if 'text' in column_type or 'varchar' in column_type or 'char' in column_type:
                search_conditions.append(column.ilike(search_pattern))
        if search_conditions:
            from sqlalchemy import or_
            count_query = count_query.where(or_(*search_conditions))
            data_query = data_query.where(or_(*search_conditions))

    # 执行计数查询
    try:
        total_count = session.exec(count_query).one()
    except Exception:
        total_count = 0

    # 执行数据查询
    try:
        results = session.exec(data_query.offset(skip).limit(limit)).all()
        items = [serialize_row(row) for row in results]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")

    return list_response(items=items, count=total_count)


def _get_model_class(model_path: str):
    """动态获取模型类"""
    import importlib
    module_path, class_name = model_path.rsplit('.', 1)
    module = importlib.import_module(module_path)
    return getattr(module, class_name)


@router.post("/users/")
def create_user(
    user_in: dict,
    session: SessionDep,
    current_user: Any = Depends(get_current_active_superuser)
) -> Any:
    """
    Create a new user (admin only)
    """
    username = user_in.get("username")
    password = user_in.get("password")
    user_type = user_in.get("user_type", "employee")
    related_id = user_in.get("related_id", 0)
    
    if not username or not password:
        return {"error": "username and password are required"}
    
    existing = crud.get_user_by_username(session=session, username=username)
    if existing:
        return {"error": "Username already exists"}
    
    user = crud.create_system_user(
        session=session,
        username=username,
        password=password,
        user_type=user_type,
        related_id=related_id,
    )
    return user


class NLQueryRequest(BaseModel):
    """自然语言查询请求"""
    query: str  # 自然语言查询，如 "查看所有在职员工"


@router.post("/nl-query")
def natural_language_query(
    request: NLQueryRequest,
    session: SessionDep,
    current_user: Any = Depends(get_current_active_superuser),
) -> Any:
    """
    使用 AI 将自然语言转换为 SQL 并执行查询（管理员专用）

    示例：
    - "查看所有在职员工"
    - "查找名称包含'张'的客户"
    - "统计各部门员工数量"
    - "查看本月签约的客户"
    """
    from app.core.nl2sql import nl_to_sql, validate_sql

    # 1. 调用 LLM 将自然语言转换为 SQL
    sql = nl_to_sql(request.query)
    if not sql:
        raise HTTPException(
            status_code=500,
            detail="AI 转换失败，请检查 DeepSeek API 配置或稍后重试"
        )

    # 2. 验证 SQL 安全性（只允许 SELECT）
    if not validate_sql(sql):
        raise HTTPException(
            status_code=400,
            detail="生成的 SQL 包含危险操作，已被拦截"
        )

    # 3. 执行 SQL 查询
    try:
        result = session.exec(text(sql))
        rows = result.fetchall()

        # 4. 序列化结果
        column_names = result.keys()
        items = []
        for row in rows:
            item = {}
            for i, col in enumerate(column_names):
                value = row[i]
                if isinstance(value, datetime):
                    item[col] = value.isoformat()
                else:
                    item[col] = value
            items.append(item)

        return success_response(
            data={
                "sql": sql,
                "items": items,
                "count": len(items),
            },
            message=f"查询成功，共 {len(items)} 条记录"
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"SQL 执行失败: {str(e)}"
        )
