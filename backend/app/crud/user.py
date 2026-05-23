"""
用户认证相关 CRUD 操作
"""
from typing import Optional
from sqlmodel import Session, select
from app.core.security import get_password_hash, verify_password
from app.models import SystemUser, Employee, Customer


def get_user_by_email(*, session: Session, email: str) -> Optional[SystemUser]:
    statement = select(SystemUser).where(
        SystemUser.email == email,
        SystemUser.deleted_at == None
    )
    return session.exec(statement).first()


def get_user_by_username(*, session: Session, username: str) -> Optional[SystemUser]:
    # 支持邮箱、员工编号、客户编号登录
    user = session.exec(
        select(SystemUser).where(
            SystemUser.email == username,
            SystemUser.deleted_at == None
        )
    ).first()
    if user:
        return user

    emp = session.exec(
        select(Employee).where(
            Employee.employee_no == username,
            Employee.deleted_at == None
        )
    ).first()
    if emp:
        user = session.exec(
            select(SystemUser).where(
                SystemUser.employee_no == emp.employee_no,
                SystemUser.deleted_at == None
            )
        ).first()
        if user:
            return user

    cust = session.exec(
        select(Customer).where(
            Customer.customer_no == username,
            Customer.deleted_at == None
        )
    ).first()
    if cust:
        user = session.exec(
            select(SystemUser).where(
                SystemUser.customer_no == cust.customer_no,
                SystemUser.deleted_at == None
            )
        ).first()
        if user:
            return user
    return None


def authenticate(*, session: Session, username: str, password: str) -> Optional[SystemUser]:
    db_user = get_user_by_username(session=session, username=username)
    if not db_user:
        return None
    verified, updated_password_hash = verify_password(password, db_user.hashed_password)
    if not verified:
        return None
    if updated_password_hash:
        db_user.hashed_password = updated_password_hash
        session.add(db_user)
        session.commit()
        session.refresh(db_user)
    return db_user


def create_system_user(
    *, session: Session, email: str, password: str,
    is_superuser: bool = False, full_name: str = None, user_type: str = "employee"
) -> SystemUser:
    db_obj = SystemUser(
        email=email,
        full_name=full_name,
        hashed_password=get_password_hash(password),
        is_superuser=is_superuser,
        is_active=True,
        user_type=user_type,
    )
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_user_password(*, session: Session, user: SystemUser, new_password: str) -> SystemUser:
    user.hashed_password = get_password_hash(new_password)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user
