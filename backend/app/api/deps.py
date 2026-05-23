from collections.abc import Generator
from datetime import datetime
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session, select

from app.core import security
from app.core.config import settings
from app.core.db import engine
from app.models import SystemUser, TokenPayload

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token",
    auto_error=False,  # 允许认证失败时不自动报错
)


def get_db() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def get_current_user(session: SessionDep, token: TokenDep) -> SystemUser:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except (InvalidTokenError, ValidationError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Could not validate credentials",
        )
    
    user = session.exec(
        select(SystemUser).where(SystemUser.email == token_data.sub)
    ).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


CurrentUser = Annotated[SystemUser, Depends(get_current_user)]


def get_current_active_superuser(current_user: CurrentUser) -> SystemUser:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="管理员权限required"
        )
    return current_user


def require_user_type(*allowed_types: str):
    """权限检查依赖：根据user_type限制访问"""
    def dependency(current_user: CurrentUser) -> SystemUser:
        if current_user.user_type not in allowed_types:
            raise HTTPException(
                status_code=403, detail=f"权限不足，需要角色: {', '.join(allowed_types)}"
            )
        return current_user
    return dependency


# 员工或管理员可访问
RequireEmployeeOrAdmin = Annotated[SystemUser, Depends(require_user_type("employee", "admin"))]

# 仅管理员可访问
RequireAdmin = Annotated[SystemUser, Depends(require_user_type("admin"))]

# 所有登录用户可访问
RequireAnyUser = CurrentUser


# ==================== Dify API Key 认证 ====================

def verify_dify_api_key(x_api_key: str = Header(..., alias="X-Api-Key")) -> bool:
    """验证 Dify API Key"""
    if not settings.DIFY_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Dify API Key 未配置"
        )
    if x_api_key != settings.DIFY_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的 API Key"
        )
    return True


def verify_dify_api_key_optional(x_api_key: str = Header(None, alias="X-Api-Key")) -> bool:
    """可选的 Dify API Key 验证（无 Key 时返回 False）"""
    if not x_api_key:
        return False
    return verify_dify_api_key(x_api_key)


# Dify 认证依赖
DifyAuth = Annotated[bool, Depends(verify_dify_api_key)]


def get_dify_or_user(
    session: SessionDep,
    x_api_key: str = Header(None, alias="X-Api-Key"),
) -> SystemUser | None:
    """Dify API Key 或用户认证（两者满足其一即可）"""
    # 1. 优先验证 API Key
    if x_api_key and settings.DIFY_API_KEY and x_api_key == settings.DIFY_API_KEY:
        return None  # Dify 认证通过，返回 None 表示系统调用
    return None


# Dify 或员工/管理员 可访问
def get_require_dify_or_employee_or_admin(
    session: SessionDep,
    x_api_key: str = Header(None, alias="X-Api-Key"),
    token: str | None = Depends(reusable_oauth2),
) -> SystemUser | None:
    """Dify 或员工/管理员认证"""
    # 1. 优先验证 API Key
    if x_api_key and settings.DIFY_API_KEY and x_api_key == settings.DIFY_API_KEY:
        return None  # Dify 认证通过

    # 2. 验证 Token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="需要认证：提供 X-Api-Key 或 Bearer Token",
        )

    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except (InvalidTokenError, ValidationError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无效的凭据",
        )

    user = session.exec(
        select(SystemUser).where(SystemUser.email == token_data.sub)
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    if user.user_type not in ("employee", "admin"):
        raise HTTPException(
            status_code=403,
            detail="权限不足，需要角色: employee 或 admin"
        )

    return user


def get_require_dify_or_admin(
    session: SessionDep,
    x_api_key: str = Header(None, alias="X-Api-Key"),
    token: str | None = Depends(reusable_oauth2),
) -> SystemUser | None:
    """Dify 或管理员认证"""
    # 1. 优先验证 API Key
    if x_api_key and settings.DIFY_API_KEY and x_api_key == settings.DIFY_API_KEY:
        return None  # Dify 认证通过

    # 2. 验证 Token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="需要认证：提供 X-Api-Key 或 Bearer Token",
        )

    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except (InvalidTokenError, ValidationError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无效的凭据",
        )

    user = session.exec(
        select(SystemUser).where(SystemUser.email == token_data.sub)
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    if user.user_type != "admin":
        raise HTTPException(
            status_code=403,
            detail="权限不足，需要角色: admin"
        )

    return user


RequireDifyOrEmployeeOrAdmin = Annotated[SystemUser | None, Depends(get_require_dify_or_employee_or_admin)]
RequireDifyOrAdmin = Annotated[SystemUser | None, Depends(get_require_dify_or_admin)]



