from typing import Any, Optional
from datetime import date

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlmodel import select, func

from app.api.deps import SessionDep, RequireAdmin, RequireEmployeeOrAdmin
from app.models import WeeklyIndustryReport, Employee
from app.core.response import success_response, list_response
from app.crud import report as report_crud

router = APIRouter(prefix="/weekly-reports", tags=["行业周报"])


@router.get("")
def list_weekly_reports(
    current_user: RequireAdmin,
    session: SessionDep,
    start_date: Optional[date] = Query(None, description="开始日期"),
    end_date: Optional[date] = Query(None, description="结束日期"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> Any:
    """获取行业周报列表（仅管理员）"""
    # 构建查询条件
    count_statement = select(func.count()).select_from(WeeklyIndustryReport)
    if start_date:
        count_statement = count_statement.where(WeeklyIndustryReport.week_start_date >= start_date)
    if end_date:
        count_statement = count_statement.where(WeeklyIndustryReport.week_end_date <= end_date)
    count = session.exec(count_statement).one()
    
    # 查询列表
    items = report_crud.get_weekly_reports(session=session, skip=skip, limit=limit)
    return list_response(items=[item.model_dump() for item in items], count=count)


@router.get("/{report_id}")
def get_weekly_report(
    report_id: int,
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
) -> Any:
    """获取行业周报详情"""
    report = session.get(WeeklyIndustryReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="周报不存在")
    return success_response(data=report.model_dump())


@router.post("")
def create_weekly_report(
    current_user: RequireAdmin,
    session: SessionDep,
    week_start_date: date = Body(...),
    week_end_date: date = Body(...),
    content: str = Body(...),
    title: Optional[str] = Body(None),
    policy_updates: Optional[str] = Body(None),
    capital_movements: Optional[str] = Body(None),
    major_events: Optional[str] = Body(None),
    risks_challenges: Optional[str] = Body(None),
    opportunities_trends: Optional[str] = Body(None),
) -> Any:
    """创建行业周报（仅管理员）"""
    report = report_crud.create_weekly_report(
        session=session,
        week_start_date=week_start_date,
        week_end_date=week_end_date,
        title=title,
        content=content,
        policy_updates=policy_updates,
        capital_movements=capital_movements,
        major_events=major_events,
        risks_challenges=risks_challenges,
        opportunities_trends=opportunities_trends,
        generated_by=current_user.email or "admin",
    )
    return success_response(data=report.model_dump(), message="周报创建成功")


@router.delete("/{report_id}")
def delete_weekly_report(
    report_id: int,
    current_user: RequireAdmin,
    session: SessionDep,
) -> Any:
    """删除行业周报（仅管理员）"""
    report = session.get(WeeklyIndustryReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="周报不存在")
    
    session.delete(report)
    session.commit()
    return success_response(message="周报删除成功")
