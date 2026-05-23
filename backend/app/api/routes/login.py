import random
import string
import io
import base64
import secrets
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Form, Request
from pydantic import BaseModel, EmailStr
from PIL import Image, ImageDraw, ImageFont
from sqlmodel import select

from app.api.deps import CurrentUser, SessionDep, get_current_active_superuser
from app.core import security
from app.core.config import settings
from app.core.security import verify_password
from app.core.response import success_response
from app.core.logging_config import logger
from app.core.redis_client import redis_client
from app.crud import user as user_crud
from app.crud import verification as verification_crud
from app.models import Message, Token, EmailVerification
from app.utils import send_email

router = APIRouter(tags=["login"])

MAX_LOGIN_ATTEMPTS = 5
LOGIN_LOCKOUT_MINUTES = 15
LOGIN_LOCKOUT_SECONDS = LOGIN_LOCKOUT_MINUTES * 60


def _check_login_rate_limit(request: Request) -> None:
    """检查登录频率限制（Redis 支持多 worker）"""
    client_ip = request.client.host if request.client else "unknown"
    key = f"ratelimit:login:{client_ip}"
    allowed, _ = redis_client.rate_limit_check(key, MAX_LOGIN_ATTEMPTS, LOGIN_LOCKOUT_SECONDS)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"登录尝试次数过多，请{LOGIN_LOCKOUT_MINUTES}分钟后再试"
        )


def _record_login_failure(request: Request) -> None:
    """记录登录失败"""
    # In-memory fallback for non-Redis environments
    client_ip = request.client.host if request.client else "unknown"
    key = f"ratelimit:login:{client_ip}"
    if not redis_client.enabled:
        import time
        from collections import defaultdict
        if not hasattr(_record_login_failure, "_local_attempts"):
            _record_login_failure._local_attempts = defaultdict(list)
        now = time.time()
        _record_login_failure._local_attempts[client_ip] = [
            t for t in _record_login_failure._local_attempts[client_ip]
            if now - t < LOGIN_LOCKOUT_SECONDS
        ]
        _record_login_failure._local_attempts[client_ip].append(now)


def _clear_login_rate_limit(request: Request) -> None:
    """登录成功后清除限制记录"""
    client_ip = request.client.host if request.client else "unknown"
    redis_client.delete(f"ratelimit:login:{client_ip}")
    if hasattr(_record_login_failure, "_local_attempts"):
        _record_login_failure._local_attempts[client_ip].clear()


class CaptchaResponse(BaseModel):
    """图片验证码响应"""
    key: str
    image: str  # base64 encoded image


class SendCodeRequest(BaseModel):
    email: EmailStr
    purpose: str  # register, login
    captcha_key: str
    captcha_code: str


def generate_captcha_code(length: int = 4) -> str:
    """生成4位数字字母验证码"""
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))


def generate_captcha_image(code: str) -> str:
    """生成验证码图片并返回base64编码"""
    # 图片尺寸
    width, height = 120, 40
    
    # 创建图片
    image = Image.new('RGB', (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(image)
    
    # 绘制干扰线
    for _ in range(3):
        x1 = random.randint(0, width)
        y1 = random.randint(0, height)
        x2 = random.randint(0, width)
        y2 = random.randint(0, height)
        draw.line([(x1, y1), (x2, y2)], fill=(200, 200, 200))
    
    # 绘制干扰点
    for _ in range(30):
        x = random.randint(0, width)
        y = random.randint(0, height)
        draw.point((x, y), fill=(random.randint(150, 200), random.randint(150, 200), random.randint(150, 200)))
    
    # 绘制验证码文字
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except:
        font = ImageFont.load_default()
    
    # 计算总宽度并居中
    char_spacing = 22  # 字符间距
    total_width = len(code) * char_spacing
    start_x = (width - total_width) // 2 + 5  # +5微调
    
    for i, char in enumerate(code):
        x = start_x + i * char_spacing + random.randint(-3, 3)
        y = random.randint(6, 12)
        draw.text((x, y), char, fill=(0, 0, 0), font=font)
    
    # 转换为base64
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    img_bytes = buffer.getvalue()
    return base64.b64encode(img_bytes).decode()


@router.post("/captcha/generate")
def generate_captcha(session: SessionDep) -> Any:
    """
    生成图片验证码
    """
    from datetime import datetime, timedelta
    
    # 生成验证码
    key = ''.join(random.choices(string.ascii_letters + string.digits, k=32))
    code = generate_captcha_code()
    expires_at = datetime.now() + timedelta(minutes=5)
    
    # 保存验证码
    verification_crud.create_captcha_verification(
        session=session,
        key=key,
        code=code,
        expires_at=expires_at,
    )
    
    # 生成图片
    image_base64 = generate_captcha_image(code)
    
    return success_response(data={"key": key, "image": image_base64})


@router.post("/captcha/verify")
def verify_captcha(session: SessionDep, key: str, code: str) -> Any:
    """
    验证图片验证码
    """
    is_valid = verification_crud.verify_captcha_code(session=session, key=key, code=code)
    if not is_valid:
        raise HTTPException(status_code=400, detail="验证码错误或已过期")
    return success_response(message="验证成功")


class VerifyResetCodeRequest(BaseModel):
    email: EmailStr
    email_code: str


@router.post("/login/verify-reset-code")
def verify_reset_code(
    session: SessionDep,
    data: VerifyResetCodeRequest,
) -> Any:
    """
    验证邮箱验证码并生成重置token
    """
    # 验证邮箱验证码
    is_valid = verification_crud.verify_email_code(
        session=session,
        email=data.email,
        code=data.email_code,
        purpose="reset_password"
    )
    if not is_valid:
        raise HTTPException(status_code=400, detail="验证码错误或已过期")

    # 检查用户是否存在
    user = user_crud.get_user_by_email(session=session, email=data.email)
    if not user:
        raise HTTPException(status_code=400, detail="该邮箱未注册")

    # 生成并存储重置token（过期时间30分钟，使用Redis）
    reset_token = secrets.token_urlsafe(32)
    token_data = f"{data.email}|{datetime.now().isoformat()}"
    redis_client.store_token(f"reset_pwd:{reset_token}", token_data, expiration=1800)

    return success_response(data={"token": reset_token}, message="验证成功")


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


@router.post("/login/reset-password")
def reset_password(
    session: SessionDep,
    data: ResetPasswordRequest,
) -> Any:
    """
    使用token重置密码
    """
    # 验证token（Redis支持）
    token_raw = redis_client.get_token_data(f"reset_pwd:{data.token}")
    if not token_raw:
        raise HTTPException(status_code=400, detail="无效的重置令牌，请重新验证邮箱")

    email_from_token = token_raw.split("|")[0]

    # 获取用户
    user = user_crud.get_user_by_email(session=session, email=email_from_token)
    if not user:
        raise HTTPException(status_code=400, detail="用户不存在")

    # 检查新密码长度
    if len(data.new_password) < 8:
        raise HTTPException(status_code=400, detail="新密码长度不能少于8个字符")

    # 更新密码
    user_crud.update_user_password(session=session, user=user, new_password=data.new_password)

    return success_response(message="密码重置成功")


@router.post("/login/send-code")
def send_verification_code(
    session: SessionDep,
    data: SendCodeRequest,
) -> Any:
    """
    发送邮箱验证码（用于注册或登录）
    需要先通过图片验证码验证
    """
    from datetime import datetime, timedelta

    # 验证图片验证码
    is_valid_captcha = verification_crud.verify_captcha_code(
        session=session,
        key=data.captcha_key,
        code=data.captcha_code,
    )
    if not is_valid_captcha:
        raise HTTPException(status_code=400, detail="图片验证码错误或已过期")

    # 验证目的
    if data.purpose not in ["register", "login", "reset_password"]:
        raise HTTPException(status_code=400, detail="无效的验证码用途")

    # 检查60秒冷却时间（检查该IP或key最近是否发送过）
    recent_email = session.exec(
        select(EmailVerification).where(
            EmailVerification.email == data.email,
            EmailVerification.created_at > datetime.now() - timedelta(seconds=60)
        )
    ).first()
    
    if recent_email:
        raise HTTPException(status_code=400, detail="发送太频繁，请60秒后再试")

    # 注册时检查邮箱是否已存在
    if data.purpose == "register":
        existing_user = user_crud.get_user_by_email(session=session, email=data.email)
        if existing_user:
            raise HTTPException(status_code=400, detail="该邮箱已被注册")

    # 生成验证码
    code = generate_verification_code()
    expires_at = datetime.now() + timedelta(minutes=10)

    # 保存验证码
    verification_crud.create_email_verification(
        session=session,
        email=data.email,
        code=code,
        purpose=data.purpose,
        expires_at=expires_at,
    )

    # 发送邮件
    purpose_text_map = {
        "register": "注册",
        "login": "登录",
        "reset_password": "密码重置"
    }
    purpose_text = purpose_text_map.get(data.purpose, "验证")
    subject = f"{settings.PROJECT_NAME} - {purpose_text}验证码"
    html_content = f"""
    <html>
    <body style="font-family: Arial, sans-serif; padding: 20px;">
        <h2>您好！</h2>
        <p>您正在请求{purpose_text}，您的验证码是：</p>
        <h1 style="color: #1890ff; font-size: 32px; letter-spacing: 8px;">{code}</h1>
        <p>验证码有效期为10分钟，请尽快使用。</p>
        <p>如果您没有发起此请求，请忽略此邮件。</p>
    </body>
    </html>
    """

    success = send_email(
        email_to=data.email,
        subject=subject,
        html_content=html_content,
    )

    if not success:
        logger.warning(f"[Login] 验证码邮件发送失败: {data.email}")

    return success_response(message="验证码已发送至您的邮箱")


def generate_verification_code(length: int = 6) -> str:
    """生成6位数字验证码"""
    return ''.join(random.choices(string.digits, k=length))


@router.post("/login/access-token", response_model=Token)
def login_access_token(
    request: Request,
    session: SessionDep,
    username: str = Form(...),
    password: str = Form(...),
    email_code: str = Form(None),  # 邮箱验证码（可选）
) -> Token:
    """
    OAuth2 compatible token login, get an access token for future requests
    支持两种模式：
    1. 用户名+密码（无验证码）- 管理员或已验证用户
    2. 用户名+密码+邮箱验证码 - 普通用户登录需要验证码
    """
    # 检查登录频率限制
    _check_login_rate_limit(request)

    # 先检查用户是否存在
    user = user_crud.get_user_by_username(session=session, username=username)
    if not user:
        _record_login_failure(request)
        raise HTTPException(status_code=400, detail="该用户不存在")

    # 检查密码
    verified, updated_password_hash = verify_password(password, user.hashed_password)
    if not verified:
        _record_login_failure(request)
        raise HTTPException(status_code=400, detail="密码错误，请重试")

    # 如果需要更新密码哈希（如 bcrypt 升级），保存
    if updated_password_hash:
        user.hashed_password = updated_password_hash
        session.add(user)
        session.commit()

    # 如果提供了验证码，验证它
    if email_code:
        # 使用邮箱验证码验证
        is_valid = verification_crud.verify_email_code(
            session=session,
            email=username if "@" in username else user.email,
            code=email_code,
            purpose="login"
        )
        if not is_valid:
            _record_login_failure(request)
            raise HTTPException(status_code=400, detail="验证码错误或已过期")

    # 登录成功，清除频率限制记录
    _clear_login_rate_limit(request)

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return Token(
        access_token=security.create_access_token(
            user.email, expires_delta=access_token_expires
        )
    )


@router.post("/login/test-token")
def test_token(current_user: CurrentUser) -> Any:
    """
    Test access token
    """
    return success_response(data={
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "is_superuser": current_user.is_superuser,
    })


@router.post("/password/change", response_model=Message)
def change_password(
    session: SessionDep, current_user: CurrentUser, body: dict
) -> Message:
    """
    Change password for current user
    """
    current_password = body.get("current_password")
    new_password = body.get("new_password")
    
    if not current_password or not new_password:
        raise HTTPException(status_code=400, detail="Missing password fields")
    
    if len(new_password) < 4:
        raise HTTPException(status_code=400, detail="New password must be at least 4 characters")
    
    user = user_crud.authenticate(
        session=session, username=current_user.email, password=current_password
    )
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect current password")

    user_crud.update_user_password(session=session, user=user, new_password=new_password)
    return success_response(message="密码修改成功")
