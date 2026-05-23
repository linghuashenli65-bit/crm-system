"""
潜在/意向用户 CRUD 操作
"""
from typing import Optional
from sqlmodel import Session, select
from app.models import PotentialUser, IntendedUser


def get_potential_user(*, session: Session, user_id: int) -> Optional[PotentialUser]:
    return session.get(PotentialUser, user_id)


def get_potential_users(*, session: Session, skip: int = 0, limit: int = 100) -> list[PotentialUser]:
    statement = select(PotentialUser).where(PotentialUser.deleted_at == None).offset(skip).limit(limit)
    return list(session.exec(statement).all())


def create_potential_user(*, session: Session, **kwargs) -> PotentialUser:
    db_obj = PotentialUser(**kwargs)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_potential_user(*, session: Session, db_obj: PotentialUser, **kwargs) -> PotentialUser:
    for key, value in kwargs.items():
        if value is not None and hasattr(db_obj, key):
            setattr(db_obj, key, value)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def get_intended_user(*, session: Session, user_id: int) -> Optional[IntendedUser]:
    return session.get(IntendedUser, user_id)


def get_intended_users(*, session: Session, skip: int = 0, limit: int = 100) -> list[IntendedUser]:
    statement = select(IntendedUser).where(IntendedUser.deleted_at == None).offset(skip).limit(limit)
    return list(session.exec(statement).all())


def create_intended_user(*, session: Session, **kwargs) -> IntendedUser:
    db_obj = IntendedUser(**kwargs)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_intended_user(*, session: Session, db_obj: IntendedUser, **kwargs) -> IntendedUser:
    for key, value in kwargs.items():
        if value is not None and hasattr(db_obj, key):
            setattr(db_obj, key, value)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj
