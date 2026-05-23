from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import select, func, or_

from app.api.deps import SessionDep, RequireEmployeeOrAdmin, RequireAdmin
from app.models import Department, SystemUser
from app.core.response import success_response, list_response
from app.crud import department as department_crud

router = APIRouter(prefix="/departments", tags=["部门管理"])


@router.get("")
def list_departments(
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """获取所有部门列表（员工和管理员可访问）"""
    from app.models import Employee
    
    count_statement = select(func.count()).select_from(Department).where(Department.deleted_at.is_(None))
    count = session.exec(count_statement).one()
    
    # 查询所有部门
    statement = select(Department).where(Department.deleted_at.is_(None)).offset(skip).limit(limit)
    items = session.exec(statement).all()
    
    # 创建部门ID到名称的映射
    dept_id_to_name = {dept.id: dept.name for dept in items}
    
    # 查询每个部门的员工人数（排除已删除的员工）
    emp_count_stmt = select(Employee.department_id, func.count(Employee.id)).where(
        or_(Employee.deleted_at.is_(None), Employee.deleted_at == None)
    ).group_by(Employee.department_id)
    emp_counts = {row[0]: row[1] for row in session.exec(emp_count_stmt).all()}
    
    result = []
    for item in items:
        dept_dict = dict(item)
        # 上级部门名称
        dept_dict["parent_name"] = dept_id_to_name.get(item.parent_id) if item.parent_id else None
        # 部门人数
        dept_dict["employee_count"] = emp_counts.get(item.id, 0)
        result.append(dept_dict)
    
    return list_response(items=result, count=count)


@router.post("")
def create_department(
    current_user: RequireAdmin,
    session: SessionDep,
    name: str,
    parent_id: int = None,
) -> Any:
    """创建部门（仅管理员）"""
    dept = department_crud.create_department(
        session=session, name=name, parent_id=parent_id, level=0 if parent_id is None else 1
    )
    return success_response(data=dict(dept), message="部门创建成功")


@router.get("/{department_id}")
def get_department(
    department_id: int,
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
) -> Any:
    """获取部门详情"""
    dept = session.get(Department, department_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    return success_response(data=dict(dept))


@router.patch("/{department_id}")
def update_department(
    department_id: int,
    current_user: RequireAdmin,
    session: SessionDep,
    **kwargs
) -> Any:
    """更新部门信息（仅管理员）"""
    dept = session.get(Department, department_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    
    for key, value in kwargs.items():
        if hasattr(dept, key) and value is not None:
            setattr(dept, key, value)
    
    session.add(dept)
    session.commit()
    session.refresh(dept)
    return success_response(data=dict(dept), message="部门更新成功")


@router.delete("/{department_id}")
def delete_department(
    department_id: int,
    current_user: RequireAdmin,
    session: SessionDep,
) -> Any:
    """软删除部门（仅管理员）"""
    dept = session.get(Department, department_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    
    from datetime import datetime
    dept.deleted_at = datetime.now()
    session.add(dept)
    session.commit()
    return success_response(message="部门已删除")
