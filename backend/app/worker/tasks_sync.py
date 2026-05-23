"""同步任务：每日日报汇总 & 每周行业周报生成（无需 Celery/Redis）"""

from datetime import date, timedelta
from typing import Optional

from sqlmodel import Session, select

from app.core.config import settings
from app.core.db import engine
from app.core.dify_workflow import call_dify_workflow, call_dify_workflow_json
from app.core.logging_config import logger
from app.models import DailyReport, Employee, DailySummaryLog, WeeklyIndustryReport


# ─────────────────────────────────────────────────────────────
# 每日日报汇总
# ─────────────────────────────────────────────────────────────

def task_daily_summary_sync(target_date_str: Optional[str] = None):
    """
    同步版本：汇总指定日期（默认今天）所有员工日报，调用 Dify 工作流生成摘要，
    存入 daily_summary_log 表。
    """
    target_date = date.fromisoformat(target_date_str) if target_date_str else date.today()
    logger.info(f"[Task:Sync-DailySummary] 开始，日期={target_date}")

    with Session(engine) as session:
        # 幂等检查：已存在则跳过
        existing = session.exec(
            select(DailySummaryLog).where(DailySummaryLog.summary_date == target_date)
        ).first()
        if existing:
            logger.info(f"[Task:Sync-DailySummary] {target_date} 已存在，跳过")
            return {"status": "skipped", "reason": "already exists"}

        # 查询当天所有日报（关联员工姓名）
        rows = session.exec(
            select(DailyReport, Employee)
            .join(Employee, DailyReport.employee_id == Employee.id)
            .where(
                DailyReport.report_date == target_date,
                DailyReport.deleted_at == None,
            )
        ).all()

        if not rows:
            logger.info(f"[Task:Sync-DailySummary] {target_date} 无日报数据，跳过")
            return {"status": "skipped", "reason": "no reports"}

        # 拼接日报文本
        report_texts = [f"【{emp.name}】\n{report.content}" for report, emp in rows]
        combined_text = "\n\n".join(report_texts)

        # 调用 Dify 工作流
        logger.info("[Task:Sync-DailySummary] 调用 Dify...")
        summary = call_dify_workflow(
            base_url=settings.DIFY_BASE_URL,
            workflow_api_key=settings.DIFY_DAILY_SUMMARY_WORKFLOW_KEY,
            inputs={
                "report_date": str(target_date),
                "reports": combined_text,
                "report_count": len(rows),
            },
        )
        logger.info("[Task:Sync-DailySummary] Dify 调用完成")

        if not summary:
            raise RuntimeError("Dify 工作流返回空结果")

        # 写入数据库
        log = DailySummaryLog(
            summary_date=target_date,
            summary_content=summary,
            sent_to_leader=False,
            created_by="system-sync",
        )
        session.add(log)
        session.commit()

    logger.info(f"[Task:Sync-DailySummary] 完成，日期={target_date}，字符数={len(summary)}")
    return {"status": "success", "date": str(target_date), "length": len(summary)}


# ─────────────────────────────────────────────────────────────
# 每周行业周报生成
# ─────────────────────────────────────────────────────────────

def task_weekly_report_sync(week_start_str: Optional[str] = None):
    """
    同步版本：生成本周行业周报，调用 Dify 工作流生成结构化周报，存入 weekly_industry_report 表。
    """
    today = date.today()
    if week_start_str:
        week_start = date.fromisoformat(week_start_str)
    else:
        week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    logger.info(f"[Task:Sync-WeeklyReport] 开始，周期={week_start}~{week_end}")

    with Session(engine) as session:
        # 幂等检查
        existing = session.exec(
            select(WeeklyIndustryReport).where(
                WeeklyIndustryReport.week_start_date == week_start,
                WeeklyIndustryReport.deleted_at == None,
            )
        ).first()
        if existing:
            logger.info(f"[Task:Sync-WeeklyReport] {week_start}~{week_end} 已存在，跳过")
            return {"status": "skipped", "reason": "already exists"}

        # 收集本周日报汇总作为背景材料
        summaries = session.exec(
            select(DailySummaryLog).where(
                DailySummaryLog.summary_date >= week_start,
                DailySummaryLog.summary_date <= week_end,
            )
        ).all()

        daily_context = (
            "\n\n".join(f"[{s.summary_date}]\n{s.summary_content}" for s in summaries)
            if summaries
            else ""
        )

        # 调用 Dify 工作流
        logger.info("[Task:Sync-WeeklyReport] 调用 Dify...")
        result = call_dify_workflow_json(
            base_url=settings.DIFY_BASE_URL,
            workflow_api_key=settings.DIFY_WEEKLY_REPORT_WORKFLOW_KEY,
            inputs={
                "week_start_date": str(week_start),
                "week_end_date": str(week_end),
                "employee_no": "",
                "employee_name": "",
            },
        )
        logger.info("[Task:Sync-WeeklyReport] Dify 调用完成")

        if not result:
            raise RuntimeError("Dify 工作流返回空结果")

        logger.info(f"[Task:Sync-WeeklyReport] 解析结果: {list(result.keys())}")

            # 生成标题：始终根据 week_start_date 计算年份和周数，忽略 Dify 返回的年份
            dify_title = result.get("title")
            year = week_start.year
            week_num = week_start.isocalendar()[1]
            if dify_title:
                # 去掉 Dify 标题中可能包含的年份和周数前缀（如"2025年第12周"）
                import re
                clean_title = re.sub(r'^\d{4}年第\d{1,2}周\s*', '', dify_title)
                title = f"{year}年第{week_num}周 {clean_title}"
            else:
                title = f"{year}年第{week_num}周 行业动态周报"

            # 写入数据库
            report = WeeklyIndustryReport(
                week_start_date=week_start,
                week_end_date=week_end,
                title=title,
                content=result.get("content") or "",
            policy_updates=result.get("policy_updates"),
            major_events=result.get("major_events"),
            opportunities_trends=result.get("opportunities_trends"),
            capital_movements=result.get("capital_movements"),
            risks_challenges=result.get("risks_challenges"),
            generated_by="system-sync",
        )
        session.add(report)
        session.commit()

    logger.info(f"[Task:Sync-WeeklyReport] 完成，周期={week_start}~{week_end}")
    return {"status": "success", "week_start": str(week_start), "week_end": str(week_end)}
