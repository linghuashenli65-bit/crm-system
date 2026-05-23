"""
日报/周报 CRUD 操作
"""
from typing import Optional
from sqlmodel import Session, select
from app.models import DailyReport, DailySummaryLog, WeeklyIndustryReport


def get_daily_report(*, session: Session, report_id: int) -> Optional[DailyReport]:
    return session.get(DailyReport, report_id)


def get_daily_reports(
    *, session: Session, employee_id: Optional[int] = None,
    start_date=None, end_date=None, skip: int = 0, limit: int = 100
) -> list[DailyReport]:
    statement = select(DailyReport).where(DailyReport.deleted_at == None)
    if employee_id:
        statement = statement.where(DailyReport.employee_id == employee_id)
    if start_date:
        statement = statement.where(DailyReport.report_date >= start_date)
    if end_date:
        statement = statement.where(DailyReport.report_date <= end_date)
    statement = statement.offset(skip).limit(limit)
    return list(session.exec(statement).all())


def create_daily_report(*, session: Session, **kwargs) -> DailyReport:
    db_obj = DailyReport(**kwargs)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def get_daily_summary_logs(*, session: Session, skip: int = 0, limit: int = 100) -> list[DailySummaryLog]:
    statement = select(DailySummaryLog).offset(skip).limit(limit)
    return list(session.exec(statement).all())


def create_daily_summary_log(*, session: Session, **kwargs) -> DailySummaryLog:
    db_obj = DailySummaryLog(**kwargs)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def get_weekly_reports(*, session: Session, skip: int = 0, limit: int = 100) -> list[WeeklyIndustryReport]:
    statement = select(WeeklyIndustryReport).where(WeeklyIndustryReport.deleted_at == None).offset(skip).limit(limit)
    return list(session.exec(statement).all())


def create_weekly_report(*, session: Session, **kwargs) -> WeeklyIndustryReport:
    db_obj = WeeklyIndustryReport(**kwargs)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj
