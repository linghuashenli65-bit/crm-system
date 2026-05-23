from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlmodel import select, func

from app.api.deps import CurrentUser, SessionDep, get_current_active_superuser
from app.crud import user as user_crud
from app.crud import verification as verification_crud
from app.models import SystemUser, Message
from app.core.response import success_response, list_response

router = APIRouter(prefix="/users", tags=["users"])


class UserRegister(BaseModel):
    email: EmailStr
    password: str
    full_name: str | None = None
    email_code: str  # 邮箱验证码


class EmailConfigUpdate(BaseModel):
    daily_email_time: str | None = None
    weekly_email_time: str | None = None


class UserUpdateMe(BaseModel):
    full_name: str | None = None
    email: EmailStr | None = None


class PasswordUpdate(BaseModel):
    current_password: str
    new_password: str


@router.post("/signup")
def register_user(
    session: SessionDep,
    data: UserRegister
) -> Any:
    """
    Register a new customer user, create potential user record
    注册需要先发送验证码
    """
    # 验证邮箱验证码
    is_valid = verification_crud.verify_email_code(
        session=session,
        email=data.email,
        code=data.email_code,
        purpose="register"
    )
    if not is_valid:
        raise HTTPException(status_code=400, detail="验证码错误或已过期")

    existing = user_crud.get_user_by_email(session=session, email=data.email)
    if existing:
        raise HTTPException(status_code=400, detail="该邮箱已被注册")

    from datetime import datetime
    from app.models import PotentialUser

    # 创建用户，设置为 customer 类型
    user = user_crud.create_system_user(
        session=session,
        email=data.email,
        password=data.password,
        full_name=data.full_name,
        user_type="customer",
    )

    # 同时创建潜在客户记录
    potential_user = PotentialUser(
        name=data.full_name or data.email.split("@")[0],
        contact_info=data.email,
        source_type="web",
        is_potential=True,
        judgment_time=datetime.now(),
    )
    session.add(potential_user)
    session.commit()
    session.refresh(potential_user)

    return success_response(
        data={
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "user_type": user.user_type,
            "potential_user_id": potential_user.id,
        },
        message="用户注册成功"
    )


@router.get("/me")
def read_user_me(current_user: CurrentUser, session: SessionDep) -> Any:
    """
    Get current user info with employee no
    """
    return success_response(data={
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "is_superuser": current_user.is_superuser,
        "is_active": current_user.is_active,
        "user_type": current_user.user_type,
        "employee_no": current_user.employee_no,
        "customer_no": current_user.customer_no,
        "daily_email_time": current_user.daily_email_time,
        "weekly_email_time": current_user.weekly_email_time,
    })


@router.put("/me/email-config")
def update_email_config(
    current_user: CurrentUser,
    session: SessionDep,
    data: EmailConfigUpdate,
) -> Any:
    """
    更新当前用户的邮件发送时间配置
    """
    if data.daily_email_time is not None:
        current_user.daily_email_time = data.daily_email_time
    if data.weekly_email_time is not None:
        current_user.weekly_email_time = data.weekly_email_time
    
    session.add(current_user)
    session.commit()
    session.refresh(current_user)
    
    return success_response(message="配置更新成功")


@router.put("/me")
def update_user_me(
    current_user: CurrentUser,
    session: SessionDep,
    data: UserUpdateMe,
) -> Any:
    """
    更新当前用户的信息（邮箱、姓名）
    """
    # 检查邮箱是否已被其他用户使用
    if data.email and data.email != current_user.email:
        existing = user_crud.get_user_by_email(session=session, email=data.email)
        if existing:
            raise HTTPException(status_code=400, detail="该邮箱已被其他用户使用")

    # 更新字段
    if data.full_name is not None:
        current_user.full_name = data.full_name
    if data.email is not None:
        current_user.email = data.email

    session.add(current_user)
    session.commit()
    session.refresh(current_user)

    return success_response(
        data={
            "id": current_user.id,
            "email": current_user.email,
            "full_name": current_user.full_name,
        },
        message="用户信息更新成功"
    )


@router.put("/me/password")
def update_password_me(
    current_user: CurrentUser,
    session: SessionDep,
    data: PasswordUpdate,
) -> Any:
    """
    修改当前用户的密码
    """
    from app.core.security import verify_password

    # 验证当前密码
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="当前密码错误")

    # 检查新密码长度
    if len(data.new_password) < 8:
        raise HTTPException(status_code=400, detail="新密码长度不能少于8个字符")

    # 更新密码
    user_crud.update_user_password(session=session, user=current_user, new_password=data.new_password)

    return success_response(message="密码修改成功")


@router.delete("/me")
def delete_user_me(
    current_user: CurrentUser,
    session: SessionDep,
) -> Any:
    """
    删除当前用户账户
    """
    from datetime import datetime

    # 软删除用户
    current_user.deleted_at = datetime.now()
    current_user.is_active = False
    session.add(current_user)
    session.commit()

    return success_response(message="账户已成功删除")


@router.get("/", dependencies=[Depends(get_current_active_superuser)])
def read_users(session: SessionDep, skip: int = 0, limit: int = 100) -> Any:
    """
    Retrieve all users (admin only)
    """
    count_statement = select(func.count()).select_from(SystemUser).where(SystemUser.deleted_at == None)
    count = session.exec(count_statement).one()

    statement = select(SystemUser).where(SystemUser.deleted_at == None).offset(skip).limit(limit)
    users = session.exec(statement).all()

    return list_response(items=[dict(user) for user in users], count=count)


@router.post("/", dependencies=[Depends(get_current_active_superuser)])
def create_user(
    *, session: SessionDep,
    email: str, password: str, is_superuser: bool = False, full_name: str = None
) -> Any:
    """
    Create new user (admin only)
    """
    existing = user_crud.get_user_by_email(session=session, email=email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already exists")

    user = user_crud.create_system_user(
        session=session,
        email=email,
        password=password,
        is_superuser=is_superuser,
        full_name=full_name,
    )
    return success_response(data=dict(user), message="用户创建成功")


@router.delete("/{user_id}", dependencies=[Depends(get_current_active_superuser)])
def delete_user(session: SessionDep, user_id: int) -> Message:
    """
    Delete a user (admin only)
    """
    user = session.get(SystemUser, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    session.delete(user)
    session.commit()
    return success_response(message="用户删除成功")
