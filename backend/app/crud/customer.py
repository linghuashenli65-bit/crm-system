"""
客户相关 CRUD 操作
"""
from typing import Optional
from sqlmodel import Session, select
from app.models import Customer, IntendedUser


def generate_customer_no(session: Session) -> str:
    """生成下一个客户编号，从 C001 开始"""
    result = session.exec(
        select(Customer.customer_no).where(Customer.deleted_at == None).order_by(Customer.id.desc())
    ).first()
    if not result:
        return "C001"
    num = int(result[1:]) + 1
    return f"C{num:03d}"


def get_customer(*, session: Session, customer_id: int) -> Optional[Customer]:
    return session.get(Customer, customer_id)


def get_customers(*, session: Session, skip: int = 0, limit: int = 100) -> list[Customer]:
    statement = select(Customer).offset(skip).limit(limit)
    return list(session.exec(statement).all())


def get_customer_by_no(*, session: Session, customer_no: str) -> Optional[Customer]:
    statement = select(Customer).where(Customer.customer_no == customer_no)
    return session.exec(statement).first()


def create_customer(*, session: Session, **kwargs) -> Customer:
    if "customer_no" not in kwargs or not kwargs["customer_no"]:
        kwargs["customer_no"] = generate_customer_no(session)
    db_obj = Customer(**kwargs)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_customer(*, session: Session, db_obj: Customer, **kwargs) -> Customer:
    for key, value in kwargs.items():
        if value is not None and hasattr(db_obj, key):
            setattr(db_obj, key, value)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj
