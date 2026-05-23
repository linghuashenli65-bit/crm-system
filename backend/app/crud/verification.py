"""
邮箱验证码 & 图片验证码 CRUD 操作
"""
from datetime import datetime, timedelta
from typing import Optional
from sqlmodel import Session, select
from app.models import EmailVerification, CaptchaVerification


def create_email_verification(*, session: Session, email: str, code: str, purpose: str, expires_at) -> EmailVerification:
    """创建邮箱验证码（自动清理旧码）"""
    old_codes = session.exec(
        select(EmailVerification).where(
            EmailVerification.email == email, EmailVerification.purpose == purpose
        )
    ).all()
    for old in old_codes:
        session.delete(old)
    session.commit()
    verification = EmailVerification(email=email, code=code, purpose=purpose, expires_at=expires_at)
    session.add(verification)
    session.commit()
    session.refresh(verification)
    return verification


def verify_email_code(*, session: Session, email: str, code: str, purpose: str) -> bool:
    """验证邮箱验证码"""
    result = session.exec(
        select(EmailVerification).where(
            EmailVerification.email == email,
            EmailVerification.code == code,
            EmailVerification.purpose == purpose,
            EmailVerification.verified == False,
        )
    ).first()
    if not result or result.expires_at < datetime.now():
        return False
    result.verified = True
    session.add(result)
    session.commit()
    return True


def get_valid_verification(*, session: Session, email: str, code: str, purpose: str) -> Optional[EmailVerification]:
    """获取有效的验证码"""
    result = session.exec(
        select(EmailVerification).where(
            EmailVerification.email == email, EmailVerification.code == code,
            EmailVerification.purpose == purpose,
        )
    ).first()
    if not result or result.expires_at < datetime.now():
        return None
    return result


def can_send_email_verification(*, session: Session, email: str) -> bool:
    """检查60秒冷却时间"""
    recent = session.exec(
        select(EmailVerification).where(
            EmailVerification.email == email,
            EmailVerification.created_at > datetime.now() - timedelta(seconds=60)
        )
    ).first()
    return recent is None


def create_captcha_verification(*, session: Session, key: str, code: str, expires_at) -> CaptchaVerification:
    old_codes = session.exec(
        select(CaptchaVerification).where(CaptchaVerification.key == key)
    ).all()
    for old in old_codes:
        session.delete(old)
    session.commit()
    captcha = CaptchaVerification(key=key, code=code, expires_at=expires_at)
    session.add(captcha)
    session.commit()
    session.refresh(captcha)
    return captcha


def verify_captcha_code(*, session: Session, key: str, code: str) -> bool:
    result = session.exec(
        select(CaptchaVerification).where(
            CaptchaVerification.key == key, CaptchaVerification.code == code,
            CaptchaVerification.used == False,
        )
    ).first()
    if not result or result.expires_at < datetime.now():
        return False
    result.used = True
    session.add(result)
    session.commit()
    return True
