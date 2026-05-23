"""定时发邮件测试任务"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

from app.core.config import settings


def send_test_email(to_email: str, subject: str, content: str) -> bool:
    """
    发送测试邮件

    Args:
        to_email: 收件人邮箱
        subject: 邮件主题
        content: 邮件内容

    Returns:
        bool: 是否发送成功
    """
    if not settings.emails_enabled:
        print("[Email] SMTP 未配置，跳过发送")
        print(f"[Email] 配置状态: SMTP_HOST={settings.SMTP_HOST}, EMAILS_FROM_EMAIL={settings.EMAILS_FROM_EMAIL}")
        return False

    try:
        # 创建邮件
        msg = MIMEMultipart()
        msg["From"] = f"{settings.EMAILS_FROM_NAME} <{settings.EMAILS_FROM_EMAIL}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        msg["Date"] = datetime.now().strftime("%a, %d %b %Y %H:%M:%S +0800")

        # 添加正文
        body = MIMEText(content, "plain", "utf-8")
        msg.attach(body)

        # 发送邮件
        if settings.SMTP_SSL:
            server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT)
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
            if settings.SMTP_TLS:
                server.starttls()

        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.sendmail(settings.EMAILS_FROM_EMAIL, [to_email], msg.as_string())
        server.quit()

        print(f"[Email] 发送成功 -> {to_email}")
        return True

    except Exception as e:
        print(f"[Email] 发送失败: {e}")
        return False


def test_send_now():
    """立即发送测试邮件"""
    print(f"[Email Test] 开始发送测试邮件，时间: {datetime.now()}")
    success = send_test_email(
        to_email="276411488@qq.com",
        subject="测试邮件 - 定时发送功能验证",
        content=f"""这是一封测试邮件

发送时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
发送者: {settings.EMAILS_FROM_EMAIL}
收件人: 276411488@qq.com

如果您收到这封邮件，说明定时发邮件功能正常工作。
""",
    )
    print(f"[Email Test] 测试{'成功' if success else '失败'}")


if __name__ == "__main__":
    test_send_now()
