"""
部门 CRUD 操作
"""
from typing import Optional
from sqlmodel import Session, select
from app.models import Department


def get_department(*, session: Session, department_id: int) -> Optional[Department]:
    return session.get(Department, department_id)


def get_departments(*, session: Session, skip: int = 0, limit: int = 100) -> list[Department]:
    statement = select(Department).where(Department.deleted_at == None).offset(skip).limit(limit)
    return list(session.exec(statement).all())


def create_department(*, session: Session, name: str, parent_id: Optional[int] = None, level: int = 0) -> Department:
    db_obj = Department(name=name, parent_id=parent_id, level=level)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj
