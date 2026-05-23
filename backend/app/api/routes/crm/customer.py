from typing import Annotated, Any, Optional
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import select, func

from app.api.deps import SessionDep, RequireEmployeeOrAdmin, RequireAdmin
from app.models import Customer, SystemUser, IntendedUser, PotentialUser, Employee
from app.core.response import success_response, list_response
from app.crud import customer as customer_crud

router = APIRouter(prefix="/customers", tags=["客户管理"])


@router.get("")
def list_customers(
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
    skip: int = 0,
    limit: int = 100,
    responsible_emp_id: Optional[int] = None,
    status: Optional[str] = None,
) -> Any:
    """获取所有客户列表（员工只能看自己负责的，管理员可看全部）"""
    from app.models import Employee
    
    # 如果是员工（非管理员），只能看自己负责的客户
    emp_filter = None
    if current_user.user_type == "employee":
        if current_user.employee_no:
            emp_filter = select(Employee.id).where(Employee.employee_no == current_user.employee_no)
        else:
            # 没有 employee_no 返回空列表
            return list_response(items=[], count=0)
    
    # count 查询
    statement = select(func.count()).select_from(Customer).where(Customer.deleted_at == None)
    if responsible_emp_id:
        statement = statement.where(Customer.responsible_emp_id == responsible_emp_id)
    elif emp_filter is not None:
        statement = statement.where(Customer.responsible_emp_id.in_(emp_filter))
    if status:
        statement = statement.where(Customer.status == status)
    count = session.exec(statement).one()
    
    # 列表查询
    query = (
        select(Customer, Employee.name.label("responsible_emp_name"))
        .outerjoin(Employee, Customer.responsible_emp_id == Employee.id)
        .where(Customer.deleted_at == None)
    )
    if responsible_emp_id:
        query = query.where(Customer.responsible_emp_id == responsible_emp_id)
    elif emp_filter is not None:
        query = query.where(Customer.responsible_emp_id.in_(emp_filter))
    if status:
        query = query.where(Customer.status == status)
    query = query.offset(skip).limit(limit)
    results = session.exec(query).all()
    
    items = []
    for row in results:
        item = dict(row[0])
        item["responsible_emp_name"] = row[1] if len(row) > 1 else None
        items.append(item)
    
    return list_response(items=items, count=count)


@router.get("/{customer_id}")
def get_customer(
    customer_id: int,
    current_user: RequireEmployeeOrAdmin,
    session: SessionDep,
) -> Any:
    """获取客户详情"""
    customer = session.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return success_response(data=dict(customer))


@router.post("")
def create_customer(
    current_user: RequireAdmin,
    session: SessionDep,
    name: str,
    contact_info: str,
    responsible_emp_id: int,
    contract_date: date,
    customer_no: Optional[str] = None,
    project_type: Optional[str] = None,
    contract_amount: Optional[float] = None,
    intended_user_id: Optional[int] = None,
) -> Any:
    """创建客户（仅管理员）"""
    # 如果手动传入编号，检查是否已存在
    if customer_no:
        existing = customer_crud.get_customer_by_no(session=session, customer_no=customer_no)

    customer = customer_crud.create_customer(
        session=session,
        name=name,
        contact_info=contact_info,
        responsible_emp_id=responsible_emp_id,
        contract_date=contract_date,
        customer_no=customer_no,
        project_type=project_type,
        contract_amount=contract_amount,
        intended_user_id=intended_user_id,
    )
    
    # 如果是从意向用户转化，则删除意向用户记录
    if intended_user_id:
        intended_user = session.get(IntendedUser, intended_user_id)
        if intended_user:
            session.delete(intended_user)
            session.commit()
            return success_response(data=dict(customer), message="客户创建成功，已从意向用户转化")
    
    return success_response(data=dict(customer), message="客户创建成功")


@router.patch("/{customer_id}")
def update_customer(
    customer_id: int,
    current_user: RequireAdmin,
    session: SessionDep,
    **kwargs
) -> Any:
    """更新客户信息（仅管理员）"""
    customer = session.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    for key, value in kwargs.items():
        if hasattr(customer, key) and value is not None:
            setattr(customer, key, value)
    
    session.add(customer)
    session.commit()
    session.refresh(customer)
    return success_response(data=dict(customer), message="客户更新成功")


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: int,
    current_user: RequireAdmin,
    session: SessionDep,
) -> Any:
    """软删除客户（仅管理员）"""
    customer = session.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    from datetime import datetime
    customer.deleted_at = datetime.now()
    session.add(customer)
    session.commit()
    return success_response(message="客户已删除")
