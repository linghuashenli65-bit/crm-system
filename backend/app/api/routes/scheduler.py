"""定时任务手动触发 API（管理员用，支持补跑历史数据）"""

from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from sqlmodel import Session, select

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.db import engine
from app.core.response import success_response
from app.models import DailySummaryLog, WeeklyIndustryReport

router = APIRouter(prefix="/scheduler", tags=["scheduler"])


def _get_celery_task(task_name: str):
    """安全获取 Celery 任务，Redis 不可用时抛出 503"""
    try:
        from app.worker.celery_app import celery_app  # noqa: F401
        if task_name == "daily_summary":
            from app.worker.tasks import task_daily_summary
            return task_daily_summary
        elif task_name == "weekly_report":
            from app.worker.tasks import task_weekly_industry_report
            return task_weekly_industry_report
        elif task_name == "test_email":
            from app.worker.tasks import task_send_test_email
            return task_send_test_email
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"任务队列不可用，请确认 Redis 和 Celery Worker 已启动：{e}",
        )


@router.post("/daily-summary/trigger")
def trigger_daily_summary(
    current_user: CurrentUser,
    target_date: Optional[date] = Query(None, description="指定日期 YYYY-MM-DD，默认今天"),
):
    """手动触发每日日报汇总任务（每天只能有一个）"""
    target_date = target_date or date.today()

    # 检查是否已存在
    with Session(engine) as session:
        existing = session.exec(
            select(DailySummaryLog).where(DailySummaryLog.summary_date == target_date)
        ).first()
        if existing:
            return success_response(
                data={"exists": True},
                message=f"{target_date} 的日报汇总已存在，无需重复生成",
            )

    task_fn = _get_celery_task("daily_summary")
    task = task_fn.delay(target_date_str=str(target_date))
    return success_response(
        data={"task_id": task.id},
        message=f"任务已提交，日期={target_date}，task_id={task.id}",
    )


@router.post("/weekly-report/trigger")
def trigger_weekly_report(
    current_user: CurrentUser,
    week_start: Optional[date] = Query(None, description="周起始日期（周一）YYYY-MM-DD，默认本周"),
):
    """手动触发行业周报生成任务（每周只能有一个）"""
    today = date.today()
    week_start = week_start or (today - timedelta(days=today.weekday()))
    week_end = week_start + timedelta(days=6)

    # 检查是否已存在
    with Session(engine) as session:
        existing = session.exec(
            select(WeeklyIndustryReport).where(
                WeeklyIndustryReport.week_start_date == week_start,
                WeeklyIndustryReport.deleted_at == None,
            )
        ).first()
        if existing:
            return success_response(
                data={"exists": True},
                message=f"{week_start}~{week_end} 的周报已存在，无需重复生成",
            )

    task_fn = _get_celery_task("weekly_report")
    task = task_fn.delay(week_start_str=str(week_start))
    return success_response(
        data={"task_id": task.id},
        message=f"任务已提交，周期={week_start}~{week_end}，task_id={task.id}",
    )


@router.get("/task/{task_id}/status")
def get_task_status(
    task_id: str,
    current_user: CurrentUser,
):
    """查询任务执行状态"""
    try:
        from app.worker.celery_app import celery_app
        result = celery_app.AsyncResult(task_id)
        return success_response(data={
            "task_id": task_id,
            "status": result.status,
            "result": result.result if result.ready() else None,
        })
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"任务队列不可用：{e}",
        )


@router.post("/test-email/trigger")
def trigger_test_email(
    current_user: CurrentUser,
    email_to: str = Query(default=settings.TEST_EMAIL_TO, description="收件邮箱"),
):
    """
    手动触发测试邮件（同步发送，不走 Celery）
    """
    from app.utils import send_email
    from app.core.config import settings
    from datetime import datetime

    target_email = email_to
    subject = f"【定时测试邮件】{datetime.now().strftime('%Y-%m-%d %H:%M')} 定时邮件功能验证"
    content = f"""您好，

这是一封来自系统的定时测试邮件。

发送时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
收件人: {target_email}
发送者: {settings.EMAILS_FROM_EMAIL}

如果您收到这封邮件，说明定时发邮件功能正常工作。

---
此邮件由系统自动发送
"""

    try:
        send_email(email_to=target_email, subject=subject, html_content=content.replace("\n", "<br>"))
        return success_response(message=f"测试邮件已发送至 {target_email}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"邮件发送失败: {str(e)}")

