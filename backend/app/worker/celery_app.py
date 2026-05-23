"""Celery 应用初始化及定时任务调度配置"""

import os
from pathlib import Path

# 确保 worker 进程也能读取 .env
env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
if env_path.exists():
    with open(env_path, encoding="utf-8") as f:
        for line in f:
            if "=" in line and not line.startswith("#"):
                key, value = line.strip().split("=", 1)
                os.environ.setdefault(key, value)

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "crm_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.worker.tasks"],  # 任务模块
)

celery_app.conf.update(
    # 时区
    timezone="Asia/Shanghai",
    enable_utc=False,
    # 任务序列化
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    # 结果过期时间（1天）
    result_expires=86400,
    # Beat 定时调度
    beat_schedule={
        # 每天 22:00 汇总日报
        "daily-summary-every-night": {
            "task": "app.worker.tasks.task_daily_summary",
            "schedule": crontab(hour=22, minute=0),
        },
        # 每周五 22:30 生成行业周报
        "weekly-industry-report-every-friday": {
            "task": "app.worker.tasks.task_weekly_industry_report",
            "schedule": crontab(hour=22, minute=30, day_of_week="fri"),
        },
        # 每天早上 09:00 发送日报汇总邮件（次日发送前一天的汇总）
        "send-daily-summary-email-every-morning": {
            "task": "app.worker.tasks.task_send_daily_summary_email",
            "schedule": crontab(hour=9, minute=0),
        },
        # 每周一早上 09:00 发送行业周报邮件
        "send-weekly-report-email-every-monday": {
            "task": "app.worker.tasks.task_send_weekly_report_email",
            "schedule": crontab(hour=9, minute=0, day_of_week="mon"),
        },
        # 每天 18:40 发送测试邮件
        "send-test-email-every-day": {
            "task": "app.worker.tasks.task_send_test_email",
            "schedule": crontab(hour=18, minute=40),
        },
    },
)
