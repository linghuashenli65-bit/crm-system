from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from pydantic.networks import EmailStr
from sqlalchemy import text
from sqlmodel import Session, select, func

from app.api.deps import SessionDep, get_current_active_superuser
from app.core.response import success_response
from app.models import Message, Employee, Department, PotentialUser, IntendedUser, Customer, SystemUser
from app.utils import generate_test_email, send_email

router = APIRouter(prefix="/utils", tags=["utils"])


class DashboardStats(BaseModel):
    employee_count: int
    department_count: int
    potential_user_count: int
    intended_user_count: int
    customer_count: int
    user_count: int


class CustomerTrendItem(BaseModel):
    date: str
    count: int


class EmployeeRankItem(BaseModel):
    name: str
    count: int


class FunnelItem(BaseModel):
    name: str
    value: int
    fill: str


# 安全表名白名单
VALID_TABLES = {"employee", "department", "potential_user", "intended_user", "customer", "user",
                "daily_report", "daily_summary_log", "weekly_industry_report",
                "email_verification", "captcha_verification"}


def safe_count(session: Session, table_name: str) -> int:
    """安全统计表记录数，表不存在返回0"""
    if table_name not in VALID_TABLES:
        return 0
    try:
        result = session.exec(text(f"SELECT COUNT(*) FROM {table_name}")).one()
        return int(result[0])
    except Exception:
        return 0


def count_active(session: Session, model) -> int:
    """统计未软删除的记录数"""
    try:
        result = session.exec(
            select(func.count()).select_from(model).where(model.deleted_at == None)
        ).one()
        return int(result)
    except Exception:
        return 0


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(session: SessionDep) -> DashboardStats:
    """
    获取仪表盘统计数据（排除软删除）
    """
    return DashboardStats(
        employee_count=count_active(session, Employee),
        department_count=count_active(session, Department),
        potential_user_count=count_active(session, PotentialUser),
        intended_user_count=count_active(session, IntendedUser),
        customer_count=count_active(session, Customer),
        user_count=count_active(session, SystemUser),
    )


@router.get("/stats/customer-trend")
def get_customer_trend(
    session: SessionDep,
    days: int = Query(default=30, ge=7, le=90),
) -> list[CustomerTrendItem]:
    """
    获取每日成交客户趋势
    """
    today = date.today()
    result = []

    for i in range(days - 1, -1, -1):
        target_date = today - timedelta(days=i)
        count = session.exec(
            text("SELECT COUNT(*) FROM customer WHERE contract_date = :target_date AND deleted_at IS NULL"),
            params={"target_date": target_date}
        ).one()
        result.append(CustomerTrendItem(
            date=target_date.strftime("%m-%d"),
            count=int(count[0])
        ))
    
    return result


@router.get("/stats/employee-rank")
def get_employee_customer_rank(
    session: SessionDep,
    limit: int = Query(default=10, ge=1, le=50),
    month: Optional[str] = Query(default=None, description="月份筛选，格式YYYY-MM，默认本月"),
) -> list[EmployeeRankItem]:
    """
    获取成交客户最多的员工排名（默认本月）
    """
    try:
        # 如果没有指定月份，默认使用本月
        if not month:
            today = date.today()
            month = today.strftime("%Y-%m")
        
        # 构建月份筛选条件
        month_start = f"{month}-01"
        # 计算月份最后一天
        year, mon = int(month.split("-")[0]), int(month.split("-")[1])
        if mon == 12:
            month_end = f"{year + 1}-01-01"
        else:
            month_end = f"{year}-{mon + 1:02d}-01"
        
        results = session.exec(
            text("""
                SELECT c.responsible_emp_id, COUNT(c.id) as cnt
                FROM customer c
                WHERE c.contract_date >= :month_start AND c.contract_date < :month_end
                  AND c.deleted_at IS NULL
                GROUP BY c.responsible_emp_id
                ORDER BY cnt DESC
                LIMIT :limit
            """),
            params={"month_start": month_start, "month_end": month_end, "limit": limit}
        ).all()
        
        rank_items = []
        for row in results:
            emp_id, count = row[0], row[1]
            emp = session.get(Employee, emp_id)
            name = emp.name if emp else f"员工{emp_id}"
            rank_items.append(EmployeeRankItem(name=name, count=int(count)))
        
        return rank_items
    except Exception:
        return []


@router.get("/stats/funnel")
def get_conversion_funnel(session: SessionDep) -> list[FunnelItem]:
    """
    获取转化漏斗数据（排除软删除）
    """
    # 潜在客户数量（排除软删除）
    potential_count = session.exec(
        select(func.count()).select_from(PotentialUser).where(PotentialUser.deleted_at == None)
    ).one()
    
    # 意向客户数量（排除软删除）
    intended_count = session.exec(
        select(func.count()).select_from(IntendedUser).where(IntendedUser.deleted_at == None)
    ).one()
    
    # 成交客户数量（排除软删除）
    customer_count = session.exec(
        select(func.count()).select_from(Customer).where(Customer.deleted_at == None)
    ).one()
    
    # 高级莫兰迪色系配色
    return [
        FunnelItem(name="潜在客户", value=int(potential_count), fill="#6B8DD6"),
        FunnelItem(name="意向客户", value=int(intended_count), fill="#7FB069"),
        FunnelItem(name="成交客户", value=int(customer_count), fill="#E8A87C"),
    ]


@router.post(
    "/test-email/",
    dependencies=[Depends(get_current_active_superuser)],
    status_code=201,
)
def test_email(email_to: EmailStr) -> Message:
    """
    Test emails.
    """
    email_data = generate_test_email(email_to=email_to)
    send_email(
        email_to=email_to,
        subject=email_data.subject,
        html_content=email_data.html_content,
    )
    return Message(message="Test email sent")


@router.get("/health-check/")
async def health_check(session: SessionDep) -> dict:
    """
    综合健康检查 - 验证应用、数据库、Redis 状态
    """
    import time
    from app.core.redis_client import redis_client

    health = {
        "status": "healthy",
        "timestamp": time.time(),
        "checks": {},
    }

    # 数据库检查
    try:
        session.exec(text("SELECT 1"))
        health["checks"]["database"] = {"status": "healthy"}
    except Exception as e:
        health["checks"]["database"] = {"status": "unhealthy", "error": str(e)}
        health["status"] = "degraded"

    # Redis 检查
    try:
        if redis_client.ping():
            health["checks"]["redis"] = {"status": "healthy"}
        else:
            health["checks"]["redis"] = {"status": "degraded", "detail": "Redis 不可用，使用降级模式"}
    except Exception as e:
        health["checks"]["redis"] = {"status": "degraded", "error": str(e)}

    # Celery 检查（仅 production）
    if settings.ENVIRONMENT != "local":
        try:
            from app.worker.celery_app import celery_app
            inspector = celery_app.control.inspect()
            active_nodes = inspector.ping() or {}
            if active_nodes:
                health["checks"]["celery"] = {"status": "healthy", "nodes": list(active_nodes.keys())}
            else:
                health["checks"]["celery"] = {"status": "degraded", "detail": "无活跃 Celery Worker"}
        except Exception as e:
            health["checks"]["celery"] = {"status": "degraded", "error": str(e)}

    if health["checks"].get("database", {}).get("status") == "unhealthy":
        from fastapi import HTTPException as FastAPIHTTPException
        raise FastAPIHTTPException(status_code=503, detail=health)

    return health
