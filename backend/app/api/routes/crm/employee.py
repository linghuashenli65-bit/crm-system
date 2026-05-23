from typing import Annotated, Any, Optional
from datetime import date
from pydantic import BaseModel

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import select, func

from app.api.deps import SessionDep, RequireEmployeeOrAdmin, RequireAdmin
from app.models import Employee, SystemUser
from app.core.response import success_response, list_response
from app.crud import employee as employee_crud

router = APIRouter(prefix="/employees", tags=["员工管理"])


class EmployeeUpdate(BaseModel):
    employee_no: Optional[str] = None
    name: Optional[str] = None
    department_id: Optional[int] = None
    position: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    status: Optional[int] = None
    hire_date: Optional[date] = None


@router.get("")
def list_employees(
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
    skip: int = 0,
    limit: int = 100,
    department_id: Optional[int] = None,
) -> Any:
    """获取所有员工列表（员工和管理员可访问）"""
    from app.models import Department
    
    statement = select(func.count()).select_from(Employee).where(Employee.deleted_at == None)
    if department_id:
        statement = statement.where(Employee.department_id == department_id)
    count = session.exec(statement).one()
    
    query = (
        select(Employee, Department.name.label("department_name"))
        .outerjoin(Department, Employee.department_id == Department.id)
        .where(Employee.deleted_at == None)
    )
    if department_id:
        query = query.where(Employee.department_id == department_id)
    query = query.offset(skip).limit(limit)
    results = session.exec(query).all()
    
    items = []
    for row in results:
        item = dict(row[0])
        item["department_name"] = row[1] if len(row) > 1 else None
        items.append(item)
    
    return list_response(items=items, count=count)


@router.get("/{employee_id}")
def get_employee(
    employee_id: int,
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
) -> Any:
    """获取员工详情"""
    emp = employee_crud.get_employee(session=session, employee_id=employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    return success_response(data=dict(emp))


@router.post("")
def create_employee(
    current_user: RequireAdmin,
    session: SessionDep,
    name: str,
    department_id: int,
    position: str,
    employee_no: Optional[str] = None,
    phone: Optional[str] = None,
    email: Optional[str] = None,
    hire_date: Optional[date] = None,
) -> Any:
    """创建员工（仅管理员）"""
    # 如果手动传入编号，检查是否已存在
    if employee_no:
        existing = employee_crud.get_employee_by_no(session=session, employee_no=employee_no)
        if existing:
            raise HTTPException(status_code=400, detail="员工工号已存在")

    emp = employee_crud.create_employee(
        session=session,
        name=name,
        department_id=department_id,
        position=position,
        employee_no=employee_no,
        phone=phone,
        email=email,
        hire_date=hire_date,
    )
    return success_response(data=dict(emp), message="员工创建成功")


@router.patch("/{employee_id}")
def update_employee(
    employee_id: int,
    current_user: RequireAdmin,
    session: SessionDep,
    employee_data: EmployeeUpdate
) -> Any:
    """更新员工信息（仅管理员）"""
    emp = employee_crud.get_employee(session=session, employee_id=employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    update_data = employee_data.model_dump(exclude_unset=True)
    emp = employee_crud.update_employee(session=session, db_obj=emp, **update_data)
    return success_response(data=dict(emp), message="员工更新成功")


@router.delete("/{employee_id}")
def delete_employee(
    employee_id: int,
    current_user: RequireAdmin,
    session: SessionDep,
) -> Any:
    """软删除员工（仅管理员）"""
    emp = session.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    from datetime import datetime
    emp.deleted_at = datetime.now()
    session.add(emp)
    session.commit()
    return success_response(message="员工已删除")
