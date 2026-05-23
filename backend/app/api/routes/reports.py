from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select, func

from app.crud import report as report_crud
from app.api.deps import CurrentUser, SessionDep
from app.core.response import success_response, list_response
from app.models import DailySummaryLog, SystemUser

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=dict)
def get_reports(
    session: SessionDep,
    current_user: CurrentUser,
    start_date: Optional[date] = Query(None, description="开始日期"),
    end_date: Optional[date] = Query(None, description="结束日期"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
) -> dict:
    """
    获取工作日报汇总列表（从 daily_summary_log 表）
    """
    # 构建查询条件
    count_statement = select(func.count()).select_from(DailySummaryLog)
    if start_date:
        count_statement = count_statement.where(DailySummaryLog.summary_date >= start_date)
    if end_date:
        count_statement = count_statement.where(DailySummaryLog.summary_date <= end_date)
    count = session.exec(count_statement).one()

    # 查询列表
    items = report_crud.get_daily_summary_logs(session=session, skip=skip, limit=limit)
    
    return list_response(items=[item.model_dump() for item in items], count=count)


def get_employee_id_from_user(session: Session, user: SystemUser) -> Optional[int]:
    """
    从用户信息中获取员工ID
    需要通过 employee_no 查找对应的员工记录
    """
    if not user.employee_no:
        return None

    from app.models import Employee
    statement = select(Employee).where(Employee.employee_no == user.employee_no)
    employee = session.exec(statement).first()
    return employee.id if employee else None
