from typing import Annotated, Any, Optional
from datetime import date

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlmodel import select, func

from app.api.deps import (
    SessionDep, CurrentUser, RequireAdmin, 
    RequireEmployeeOrAdmin
)
from app.models import DailyReport, SystemUser, Employee
from app.core.response import success_response, list_response
from app.crud import report as report_crud

router = APIRouter(prefix="/daily-reports", tags=["日报管理"])


@router.get("")
def list_daily_reports(
    current_user: RequireAdmin,
    session: SessionDep,
    employee_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """获取日报列表（仅管理员）"""
    # 查询总数（排除软删除）
    count_statement = select(func.count()).select_from(DailyReport).where(DailyReport.deleted_at == None)
    if employee_id:
        count_statement = count_statement.where(DailyReport.employee_id == employee_id)
    if start_date:
        count_statement = count_statement.where(DailyReport.report_date >= start_date)
    if end_date:
        count_statement = count_statement.where(DailyReport.report_date <= end_date)
    count = session.exec(count_statement).one()
    
    # 查询列表
    items = report_crud.get_daily_reports(
        session=session,
        employee_id=employee_id,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit
    )
    return list_response(items=[item.model_dump() for item in items], count=count)


@router.get("/my")
def list_my_daily_reports(
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """获取我的日报列表"""
    # 根据 employee_no 查找员工ID
    employee = session.exec(
        select(Employee).where(Employee.employee_no == current_user.employee_no)
    ).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="员工信息不存在")
    
    # 查询总数
    count_statement = select(func.count()).select_from(DailyReport).where(
        DailyReport.employee_id == employee.id,
        DailyReport.deleted_at == None
    )
    if start_date:
        count_statement = count_statement.where(DailyReport.report_date >= start_date)
    if end_date:
        count_statement = count_statement.where(DailyReport.report_date <= end_date)
    count = session.exec(count_statement).one()
    
    # 查询列表
    items = report_crud.get_daily_reports(
        session=session,
        employee_id=employee.id,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit
    )
    return list_response(items=[item.model_dump() for item in items], count=count)


@router.get("/{report_id}")
def get_daily_report(
    report_id: int,
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
) -> Any:
    """获取日报详情"""
    report = session.get(DailyReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Daily report not found")
    return success_response(data=report.model_dump())


@router.post("")
def create_daily_report(
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
    report_date: date = Body(...),
    content: str = Body(...),
) -> Any:
    """创建日报"""
    # 根据 employee_no 查找员工ID
    employee = session.exec(
        select(Employee).where(Employee.employee_no == current_user.employee_no)
    ).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="员工信息不存在")
    
    report = report_crud.create_daily_report(
        session=session,
        employee_id=employee.id,
        report_date=report_date,
        content=content,
    )
    return success_response(data=report.model_dump(), message="日报创建成功")


@router.patch("/{report_id}")
def update_daily_report(
    report_id: int,
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
    **kwargs
) -> Any:
    """更新日报"""
    report = session.get(DailyReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Daily report not found")
    
    # 非管理员只能修改自己的日报
    if not current_user.is_superuser:
        employee = session.exec(
            select(Employee).where(Employee.employee_no == current_user.employee_no)
        ).first()
        if not employee or report.employee_id != employee.id:
            raise HTTPException(status_code=403, detail="只能修改自己的日报")
    
    for key, value in kwargs.items():
        if hasattr(report, key) and value is not None:
            setattr(report, key, value)
    
    session.add(report)
    session.commit()
    session.refresh(report)
    return success_response(data=report.model_dump(), message="日报更新成功")


@router.delete("/{report_id}")
def delete_daily_report(
    report_id: int,
    current_user: RequireAdmin,
    session: SessionDep,
) -> Any:
    """删除日报（仅管理员）"""
    report = session.get(DailyReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Daily report not found")
    
    session.delete(report)
    session.commit()
    return success_response(message="日报删除成功")
