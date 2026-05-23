from typing import Annotated, Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import select, func

from app.api.deps import SessionDep, RequireDifyOrEmployeeOrAdmin, RequireDifyOrAdmin
from app.models import PotentialUser, IntendedUser, SystemUser, Employee
from app.core.response import success_response, list_response
from app.crud import potential_user as pu_crud

router = APIRouter(prefix="/users", tags=["用户管理"])


# ==================== Potential User ====================

@router.get("/potential")
def list_potential_users(
    current_user: RequireDifyOrEmployeeOrAdmin,
    session: SessionDep,
    skip: int = 0,
    limit: int = 100,
    is_potential: Optional[bool] = None,
) -> Any:
    """获取所有潜在用户（员工和管理员可访问）"""
    statement = select(func.count()).select_from(PotentialUser).where(PotentialUser.deleted_at == None)
    if is_potential is not None:
        statement = statement.where(PotentialUser.is_potential == is_potential)
    count = session.exec(statement).one()
    
    query = select(PotentialUser).where(PotentialUser.deleted_at == None)
    if is_potential is not None:
        query = query.where(PotentialUser.is_potential == is_potential)
    query = query.offset(skip).limit(limit)
    items = session.exec(query).all()
    
    return list_response(items=[dict(item) for item in items], count=count)


@router.get("/potential/{user_id}")
def get_potential_user(
    user_id: int,
    current_user: RequireDifyOrEmployeeOrAdmin,
    session: SessionDep,
) -> Any:
    """获取潜在用户详情"""
    user = session.get(PotentialUser, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Potential user not found")
    return success_response(data=dict(user))


@router.post("/potential")
def create_potential_user(
    current_user: RequireDifyOrAdmin,
    session: SessionDep,
    **kwargs
) -> Any:
    """创建潜在用户（仅管理员）"""
    user = pu_crud.create_potential_user(session=session, **kwargs)
    return success_response(data=dict(user), message="潜在用户创建成功")


@router.patch("/potential/{user_id}")
def update_potential_user(
    user_id: int,
    current_user: RequireDifyOrAdmin,
    session: SessionDep,
    **kwargs
) -> Any:
    """更新潜在用户（仅管理员）"""
    user = session.get(PotentialUser, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Potential user not found")
    
    for key, value in kwargs.items():
        if hasattr(user, key) and value is not None:
            setattr(user, key, value)
    
    session.add(user)
    session.commit()
    session.refresh(user)
    return success_response(data=dict(user), message="潜在用户更新成功")


@router.delete("/potential/{user_id}")
def delete_potential_user(
    user_id: int,
    current_user: RequireDifyOrAdmin,
    session: SessionDep,
) -> Any:
    """软删除潜在用户（仅管理员）"""
    user = session.get(PotentialUser, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Potential user not found")
    
    from datetime import datetime
    user.deleted_at = datetime.now()
    session.add(user)
    session.commit()
    return success_response(message="潜在用户已删除")


class ConvertPotentialRequest(BaseModel):
    """转化潜在用户请求"""
    responsible_emp_id: int
    project_type: Optional[str] = None
    intention_level: str = "medium"
    intention_desc: Optional[str] = None


@router.post("/potential/{user_id}/convert")
def convert_potential_to_intended(
    user_id: int,
    current_user: RequireDifyOrEmployeeOrAdmin,
    session: SessionDep,
    convert_data: ConvertPotentialRequest,
) -> Any:
    """将潜在用户转化为意向用户（管理员或员工）"""
    potential_user = session.get(PotentialUser, user_id)
    if not potential_user:
        raise HTTPException(status_code=404, detail="Potential user not found")
    
    from datetime import datetime
    # 创建意向用户
    intended_user = IntendedUser(
        potential_user_id=potential_user.id,
        name=potential_user.name,
        contact_info=potential_user.contact_info or "",
        responsible_emp_id=convert_data.responsible_emp_id,
        project_type=convert_data.project_type or potential_user.matched_project,
        intention_level=convert_data.intention_level,
        intention_desc=convert_data.intention_desc,
        status="active",
    )
    session.add(intended_user)
    session.flush()
    
    # 软删除潜在用户
    potential_user.deleted_at = datetime.now()
    session.add(potential_user)
    session.commit()
    session.refresh(intended_user)
    
    return success_response(data=dict(intended_user), message="潜在用户已转化为意向用户")


# ==================== Intended User ====================

@router.get("/intended")
def list_intended_users(
    current_user: RequireDifyOrEmployeeOrAdmin,
    session: SessionDep,
    skip: int = 0,
    limit: int = 100,
    responsible_emp_id: Optional[int] = None,
    status: Optional[str] = None,
) -> Any:
    """获取所有意向用户（员工只能看自己负责的，管理员可看全部）"""
    from app.models import Employee
    
    # 如果是员工（非管理员），只能看自己负责的意向用户
    emp_filter = None
    if current_user.user_type == "employee":
        if current_user.employee_no:
            emp_filter = select(Employee.id).where(Employee.employee_no == current_user.employee_no)
        else:
            # 没有 employee_no 返回空列表
            return list_response(items=[], count=0)
    
    # count 查询
    statement = select(func.count()).select_from(IntendedUser).where(IntendedUser.deleted_at == None)
    if responsible_emp_id:
        statement = statement.where(IntendedUser.responsible_emp_id == responsible_emp_id)
    elif emp_filter is not None:
        statement = statement.where(IntendedUser.responsible_emp_id.in_(emp_filter))
    if status:
        statement = statement.where(IntendedUser.status == status)
    count = session.exec(statement).one()
    
    # 列表查询
    query = (
        select(IntendedUser, Employee.name.label("responsible_emp_name"))
        .outerjoin(Employee, IntendedUser.responsible_emp_id == Employee.id)
        .where(IntendedUser.deleted_at == None)
    )
    if responsible_emp_id:
        query = query.where(IntendedUser.responsible_emp_id == responsible_emp_id)
    elif emp_filter is not None:
        query = query.where(IntendedUser.responsible_emp_id.in_(emp_filter))
    if status:
        query = query.where(IntendedUser.status == status)
    query = query.offset(skip).limit(limit)
    results = session.exec(query).all()
    
    items = []
    for row in results:
        item = dict(row[0])
        item["responsible_emp_name"] = row[1] if len(row) > 1 else None
        items.append(item)
    
    return list_response(items=items, count=count)


@router.get("/intended/{user_id}")
def get_intended_user(
    user_id: int,
    current_user: RequireDifyOrEmployeeOrAdmin,
    session: SessionDep,
) -> Any:
    """获取意向用户详情"""
    user = pu_crud.get_intended_user(session=session, user_id=user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Intended user not found")
    return success_response(data=dict(user))


@router.post("/intended")
def create_intended_user(
    current_user: RequireDifyOrAdmin,
    session: SessionDep,
    from_potential_id: Optional[int] = None,
    **kwargs
) -> Any:
    """创建意向用户，可选地从潜在用户转化而来（仅管理员）"""
    user = pu_crud.create_intended_user(session=session, **kwargs)
    
    # 如果是从潜在用户转化，则删除潜在用户记录
    if from_potential_id:
        potential_user = session.get(PotentialUser, from_potential_id)
        if potential_user:
            session.delete(potential_user)
            session.commit()
            return success_response(data=dict(user), message="意向用户创建成功，已从潜在用户转化")
    
    return success_response(data=dict(user), message="意向用户创建成功")


@router.patch("/intended/{user_id}")
def update_intended_user(
    user_id: int,
    current_user: RequireDifyOrAdmin,
    session: SessionDep,
    **kwargs
) -> Any:
    """更新意向用户（仅管理员）"""
    user = pu_crud.get_intended_user(session=session, user_id=user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Intended user not found")

    user = pu_crud.update_intended_user(session=session, db_obj=user, **kwargs)
    return success_response(data=dict(user), message="意向用户更新成功")


@router.delete("/intended/{user_id}")
def delete_intended_user(
    user_id: int,
    current_user: RequireDifyOrEmployeeOrAdmin,
    session: SessionDep,
) -> Any:
    """软删除意向用户（管理员或员工）"""
    user = session.get(IntendedUser, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Intended user not found")
    
    from datetime import datetime
    user.deleted_at = datetime.now()
    session.add(user)
    session.commit()
    return success_response(message="意向用户已删除")


class ConvertIntendedRequest(BaseModel):
    """转化意向用户请求"""
    customer_no: str
    responsible_emp_id: int
    contract_date: str
    contract_amount: Optional[float] = None


@router.post("/intended/{user_id}/convert")
def convert_intended_to_customer(
    user_id: int,
    current_user: RequireDifyOrEmployeeOrAdmin,
    session: SessionDep,
    convert_data: ConvertIntendedRequest,
) -> Any:
    """将意向用户转化为客户（管理员或员工）"""
    from app.models import Customer
    
    intended_user = session.get(IntendedUser, user_id)
    if not intended_user:
        raise HTTPException(status_code=404, detail="Intended user not found")
    
    # 创建客户
    customer = Customer(
        intended_user_id=intended_user.id,
        customer_no=convert_data.customer_no,
        name=intended_user.name,
        contact_info=intended_user.contact_info,
        responsible_emp_id=convert_data.responsible_emp_id,
        project_type=intended_user.project_type,
        contract_date=convert_data.contract_date,
        contract_amount=convert_data.contract_amount,
        status="active",
    )
    session.add(customer)
    session.flush()
    
    # 软删除意向用户并标记已转化
    from datetime import datetime
    intended_user.deleted_at = datetime.now()
    intended_user.status = "converted"
    intended_user.converted_customer_id = customer.id
    session.add(intended_user)
    session.commit()
    session.refresh(customer)
    
    return success_response(data=dict(customer), message="意向用户已转化为客户")
