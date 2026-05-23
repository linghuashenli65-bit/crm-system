"""Celery 任务：每日日报汇总 & 每周行业周报生成"""

import smtplib
from datetime import date, datetime, timedelta
from typing import Optional

from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from sqlmodel import Session, select

from app.core.config import settings
from app.core.db import engine
from app.core.dify_workflow import call_dify_workflow, call_dify_workflow_json
from app.core.logging_config import logger
from app.models import DailyReport, Employee, DailySummaryLog, WeeklyIndustryReport, SystemUser
from app.worker.celery_app import celery_app


def send_email(to_email: str, subject: str, content: str) -> bool:
    """发送邮件"""
    if not settings.emails_enabled or not to_email:
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = f"{settings.EMAILS_FROM_NAME} <{settings.EMAILS_FROM_EMAIL}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        msg["Date"] = datetime.now().strftime("%a, %d %b %Y %H:%M:%S +0800")
        msg.attach(MIMEText(content, "plain", "utf-8"))
        if settings.SMTP_SSL:
            server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT)
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
            if settings.SMTP_TLS:
                server.starttls()
        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.sendmail(settings.EMAILS_FROM_EMAIL, [to_email], msg.as_string())
        server.quit()
        logger.info(f"[Email] 发送成功 -> {to_email}")
        return True
    except Exception as e:
        logger.error(f"[Email] 发送失败: {e}")
        return False


def get_admin_emails(session: Session) -> list[str]:
    """获取所有管理员的邮箱"""
    admins = session.exec(
        select(SystemUser).where(
            SystemUser.is_superuser == True,
            SystemUser.is_active == True,
            SystemUser.deleted_at == None,
        )
    ).all()
    return [admin.email for admin in admins if admin.email]


# ─────────────────────────────────────────────────────────────
# 每日日报汇总
# ─────────────────────────────────────────────────────────────

@celery_app.task(name="app.worker.tasks.task_daily_summary", bind=True, max_retries=3)
def task_daily_summary(self, target_date_str: Optional[str] = None):
    """
    汇总指定日期（默认今天）所有员工日报，调用 Dify 工作流生成摘要，
    存入 daily_summary_log 表。
    """
    target_date = date.fromisoformat(target_date_str) if target_date_str else date.today()
    logger.info(f"[Task:DailySummary] 开始，日期={target_date}")

    try:
        with Session(engine) as session:
            # 幂等检查：已存在则跳过
            existing = session.exec(
                select(DailySummaryLog).where(DailySummaryLog.summary_date == target_date)
            ).first()
            if existing:
                logger.info(f"[Task:DailySummary] {target_date} 已存在，跳过")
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
                logger.info(f"[Task:DailySummary] {target_date} 无日报数据，跳过")
                return {"status": "skipped", "reason": "no reports"}

            # 拼接日报文本
            report_texts = [f"【{emp.name}】\n{report.content}" for report, emp in rows]
            combined_text = "\n\n".join(report_texts)

            # 调用 Dify 工作流
            logger.info("[Task:DailySummary] 调用 Dify...")
            summary = call_dify_workflow(
                base_url=settings.DIFY_BASE_URL,
                workflow_api_key=settings.DIFY_DAILY_SUMMARY_WORKFLOW_KEY,
                inputs={
                    "report_date": str(target_date),
                    "reports": combined_text,
                    "report_count": len(rows),
                },
            )
            logger.info("[Task:DailySummary] Dify 调用完成")

            if not summary:
                raise RuntimeError("Dify 工作流返回空结果")

            # 写入数据库
            log = DailySummaryLog(
                summary_date=target_date,
                summary_content=summary,
                sent_to_leader=False,
                created_by="system-celery",
            )
            session.add(log)
            session.commit()

        logger.info(f"[Task:DailySummary] 完成，日期={target_date}，字符数={len(summary)}")
        return {"status": "success", "date": str(target_date), "length": len(summary)}

    except Exception as exc:
        logger.error(f"[Task:DailySummary] 失败: {exc}，将在 60s 后重试")
        raise self.retry(exc=exc, countdown=60)


# ─────────────────────────────────────────────────────────────
# 每周行业周报生成
# ─────────────────────────────────────────────────────────────

@celery_app.task(name="app.worker.tasks.task_weekly_industry_report", bind=True, max_retries=3)
def task_weekly_industry_report(self, week_start_str: Optional[str] = None):
    """
    生成本周行业周报，调用 Dify 工作流生成结构化周报，存入 weekly_industry_report 表。
    """
    today = date.today()
    if week_start_str:
        week_start = date.fromisoformat(week_start_str)
    else:
        week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    logger.info(f"[Task:WeeklyReport] 开始，周期={week_start}~{week_end}")

    try:
        with Session(engine) as session:
            # 幂等检查
            existing = session.exec(
                select(WeeklyIndustryReport).where(
                    WeeklyIndustryReport.week_start_date == week_start,
                    WeeklyIndustryReport.deleted_at == None,
                )
            ).first()
            if existing:
                logger.info(f"[Task:WeeklyReport] {week_start}~{week_end} 已存在，跳过")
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
            logger.info("[Task:WeeklyReport] 调用 Dify...")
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
            logger.info("[Task:WeeklyReport] Dify 调用完成")

            if not result:
                raise RuntimeError("Dify 工作流返回空结果")

            logger.info(f"[Task:WeeklyReport] 解析结果: {list(result.keys())}")

            # 生成标题（优先使用 Dify 返回的标题，否则根据实际日期生成）
            dify_title = result.get("title")
            if dify_title and "2026" not in str(dify_title) and "2025" not in str(dify_title):
                # Dify 返回的标题不包含年份，使用实际日期
                title = f"{week_start.year}年第{week_start.isocalendar()[1]}周 {dify_title}"
            else:
                title = dify_title or f"{week_start.year}年第{week_start.isocalendar()[1]}周 行业动态周报"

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
                generated_by="system-celery",
            )
            session.add(report)
            session.commit()

        logger.info(f"[Task:WeeklyReport] 完成，周期={week_start}~{week_end}")
        return {"status": "success", "week_start": str(week_start), "week_end": str(week_end)}

    except Exception as exc:
        logger.error(f"[Task:WeeklyReport] 失败: {exc}，将在 60s 后重试")
        raise self.retry(exc=exc, countdown=60)


# ─────────────────────────────────────────────────────────────
# 发送日报汇总邮件（定时任务，次日早上发送）
# ─────────────────────────────────────────────────────────────

@celery_app.task(name="app.worker.tasks.task_send_daily_summary_email", bind=True, max_retries=3)
def task_send_daily_summary_email(self, target_date_str: Optional[str] = None):
    """
    发送日报汇总邮件给所有管理员
    """
    yesterday = date.fromisoformat(target_date_str) if target_date_str else date.today() - timedelta(days=1)
    logger.info(f"[Task:SendDailySummaryEmail] 开始，日期={yesterday}")

    try:
        with Session(engine) as session:
            # 获取所有管理员邮箱
            admin_emails = get_admin_emails(session)
            if not admin_emails:
                logger.warning(f"[Task:SendDailySummaryEmail] 未配置管理员邮箱，跳过")
                return {"status": "skipped", "reason": "no admin email configured"}

            # 获取最新的日报汇总
            summary = session.exec(
                select(DailySummaryLog)
                .where(DailySummaryLog.summary_date == yesterday)
                .order_by(DailySummaryLog.created_at.desc())
            ).first()

            if not summary:
                logger.warning(f"[Task:SendDailySummaryEmail] {yesterday} 无日报汇总，跳过")
                return {"status": "skipped", "reason": "no summary found"}

            # 发送邮件给所有管理员
            subject = f"【日报汇总】{yesterday} 员工工作日报汇总"
            content = f"""您好，

以下是 {yesterday} 的员工工作日报汇总：

{summary.summary_content}

---
此邮件由系统自动发送
"""
            
            success_count = 0
            for email in admin_emails:
                if send_email(email, subject, content):
                    success_count += 1

            # 更新发送状态
            summary.sent_to_leader = True
            summary.sent_at = datetime.now()
            session.add(summary)
            session.commit()
            
            logger.info(f"[Task:SendDailySummaryEmail] 发送成功 {success_count}/{len(admin_emails)} -> {admin_emails}")
            return {"status": "success", "sent_count": success_count, "total": len(admin_emails)}

    except Exception as exc:
        logger.error(f"[Task:SendDailySummaryEmail] 失败: {exc}，将在 60s 后重试")
        raise self.retry(exc=exc, countdown=60)


# ─────────────────────────────────────────────────────────────
# 发送行业周报邮件（定时任务，周一早上发送）
# ─────────────────────────────────────────────────────────────

@celery_app.task(name="app.worker.tasks.task_send_weekly_report_email", bind=True, max_retries=3)
def task_send_weekly_report_email(self, week_start_str: Optional[str] = None):
    """
    发送行业周报邮件给所有管理员
    """
    today = date.today()
    if week_start_str:
        week_start = date.fromisoformat(week_start_str)
    else:
        week_start = today - timedelta(days=today.weekday() + 7)  # 上周一
    week_end = week_start + timedelta(days=6)
    week_range = f"{week_start}~{week_end}"

    logger.info(f"[Task:SendWeeklyReportEmail] 开始，周期={week_range}")

    try:
        with Session(engine) as session:
            # 获取所有管理员邮箱
            admin_emails = get_admin_emails(session)
            if not admin_emails:
                logger.warning(f"[Task:SendWeeklyReportEmail] 未配置管理员邮箱，跳过")
                return {"status": "skipped", "reason": "no admin email configured"}

            # 获取最新的周报
            report = session.exec(
                select(WeeklyIndustryReport)
                .where(WeeklyIndustryReport.week_start_date == week_start)
                .order_by(WeeklyIndustryReport.created_at.desc())
            ).first()

            if not report:
                logger.warning(f"[Task:SendWeeklyReportEmail] {week_range} 无周报，跳过")
                return {"status": "skipped", "reason": "no report found"}

            # 发送邮件给所有管理员
            subject = f"【行业周报】{report.title or week_range} 行业动态周报"
            content_lines = [f"您好，\n", f"以下是 {week_range} 的行业动态周报：\n"]
            if report.content:
                content_lines.append(f"\n【概述】\n{report.content}")
            if report.policy_updates:
                content_lines.append(f"\n【政策动态】\n{report.policy_updates}")
            if report.capital_movements:
                content_lines.append(f"\n【资本动态】\n{report.capital_movements}")
            if report.major_events:
                content_lines.append(f"\n【重大事件】\n{report.major_events}")
            if report.risks_challenges:
                content_lines.append(f"\n【风险与挑战】\n{report.risks_challenges}")
            if report.opportunities_trends:
                content_lines.append(f"\n【机遇与趋势】\n{report.opportunities_trends}")
            content_lines.append("\n---\n此邮件由系统自动发送")
            content = "".join(content_lines)

            success_count = 0
            for email in admin_emails:
                if send_email(email, subject, content):
                    success_count += 1

            # 更新发送状态
            report.sent_to_leader = True
            report.sent_at = datetime.now()
            session.add(report)
            session.commit()
            
            logger.info(f"[Task:SendWeeklyReportEmail] 发送成功 {success_count}/{len(admin_emails)} -> {admin_emails}")
            return {"status": "success", "sent_count": success_count, "total": len(admin_emails)}

    except Exception as exc:
        logger.error(f"[Task:SendWeeklyReportEmail] 失败: {exc}，将在 60s 后重试")
        raise self.retry(exc=exc, countdown=60)


# ─────────────────────────────────────────────────────────────
# 每日测试邮件（每天 18:40 发送）
# ─────────────────────────────────────────────────────────────

@celery_app.task(name="app.worker.tasks.task_send_test_email", bind=True, max_retries=3)
def task_send_test_email(self):
    """
    每天 18:40 发送测试邮件给指定邮箱
    """
    target_email = settings.TEST_EMAIL_TO
    logger.info(f"[Task:SendTestEmail] 开始，发送至 {target_email}")

    try:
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
        
        if send_email(target_email, subject, content):
            logger.info(f"[Task:SendTestEmail] 发送成功 -> {target_email}")
            return {"status": "success", "email": target_email}
        else:
            logger.error(f"[Task:SendTestEmail] 发送失败")
            return {"status": "failed", "email": target_email}

    except Exception as exc:
        logger.error(f"[Task:SendTestEmail] 失败: {exc}，将在 60s 后重试")
        raise self.retry(exc=exc, countdown=60)
