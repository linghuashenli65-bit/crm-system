"""
员工 CRUD 操作
"""
from typing import Optional
from sqlmodel import Session, select
from app.models import Employee


def generate_employee_no(session: Session) -> str:
    """生成下一个员工工号，从 EMP001 开始"""
    result = session.exec(
        select(Employee.employee_no).where(Employee.deleted_at == None).order_by(Employee.id.desc())
    ).first()
    if not result:
        return "EMP001"
    num = int(result[3:]) + 1
    return f"EMP{num:03d}"


def get_employee(*, session: Session, employee_id: int) -> Optional[Employee]:
    return session.get(Employee, employee_id)


def get_employees(*, session: Session, skip: int = 0, limit: int = 100) -> list[Employee]:
    statement = select(Employee).where(Employee.deleted_at == None).offset(skip).limit(limit)
    return list(session.exec(statement).all())


def get_employee_by_no(*, session: Session, employee_no: str) -> Optional[Employee]:
    statement = select(Employee).where(Employee.employee_no == employee_no)
    return session.exec(statement).first()


def create_employee(
    *, session: Session, name: str, department_id: int, position: str,
    employee_no: Optional[str] = None, phone: Optional[str] = None,
    email: Optional[str] = None, hire_date=None
) -> Employee:
    if not employee_no:
        employee_no = generate_employee_no(session)
    db_obj = Employee(
        employee_no=employee_no, name=name, department_id=department_id,
        position=position, phone=phone, email=email, hire_date=hire_date
    )
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_employee(*, session: Session, db_obj: Employee, **kwargs) -> Employee:
    for key, value in kwargs.items():
        if value is not None and hasattr(db_obj, key):
            setattr(db_obj, key, value)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj
