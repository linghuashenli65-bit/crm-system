"""Dify 专用 API 路由"""

from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Header
from pydantic import BaseModel
from sqlmodel import Session, select

from app.api.deps import SessionDep, verify_dify_api_key, verify_dify_api_key_optional
from app.models import PotentialUser, IntendedUser, Customer, Employee
from app.core.response import success_response

router = APIRouter(prefix="/dify", tags=["Dify 集成"])


class DifyUserInput(BaseModel):
    """Dify 用户输入格式"""
    name: str
    contact_info: Optional[str] = None
    source_content: Optional[str] = None
    matched_project: str = "none"  # singapore, germany, none
    is_potential: bool = True
    potential_score: Optional[int] = None  # 0-100


# ==================== Dify 统一接口 ====================

@router.post("/user")
def dify_create_or_query_user(
    session: SessionDep,
    x_api_key: bool = Depends(verify_dify_api_key),
    user_data: DifyUserInput = Body(...),
) -> Any:
    """Dify 专用：创建或查询用户

    输入 JSON 格式：
    {
      "name": "姓名",
      "contact_info": "联系方式",
      "source_content": "用户信息",
      "matched_project": "singapore/germany/none"
    }

    输出 JSON 格式：
    {
      "name": "姓名",
      "contact_info": "联系方式",
      "source_content": "用户信息",
      "matched_project": "singapore/germany/none"
    }
    """
    if not user_data.name:
        raise HTTPException(status_code=400, detail="name 参数必填")

    # 检查是否已存在同名用户
    existing_user = session.exec(
        select(PotentialUser).where(
            PotentialUser.name == user_data.name,
            PotentialUser.deleted_at == None
        )
    ).first()

    if existing_user:
        # 已存在，返回现有用户信息
        return success_response(
            data={
                "name": existing_user.name,
                "contact_info": existing_user.contact_info,
                "source_content": existing_user.source_content,
                "matched_project": existing_user.matched_project,
                "is_potential": existing_user.is_potential,
                "potential_score": existing_user.potential_score,
            },
            message="用户已存在"
        )

    # 创建新用户
    user = PotentialUser(
        name=user_data.name,
        contact_info=user_data.contact_info,
        source_content=user_data.source_content or "",
        is_potential=user_data.is_potential,
        potential_score=user_data.potential_score,
        matched_project=user_data.matched_project or "none",
        judgment_time=datetime.now(),
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    return success_response(
        data={
            "name": user.name,
            "contact_info": user.contact_info,
            "source_content": user.source_content,
            "matched_project": user.matched_project,
            "is_potential": user.is_potential,
            "potential_score": user.potential_score,
        },
        message="用户创建成功"
    )


# ==================== 批量创建用户 ====================

class DifyBatchUserInput(BaseModel):
    """Dify 批量用户输入"""
    users: list[DifyUserInput]


@router.post("/users/batch")
def dify_batch_create_users(
    session: SessionDep,
    x_api_key: bool = Depends(verify_dify_api_key),
    batch_data: DifyBatchUserInput = Body(...),
) -> Any:
    """Dify 专用：批量创建用户"""
    created = []
    skipped = []

    for user_data in batch_data.users:
        if not user_data.name:
            continue

        existing_user = session.exec(
            select(PotentialUser).where(
                PotentialUser.name == user_data.name,
                PotentialUser.deleted_at == None
            )
        ).first()

        if existing_user:
            skipped.append(user_data.name)
            continue

        user = PotentialUser(
            name=user_data.name,
            contact_info=user_data.contact_info,
            source_content=user_data.source_content,
            is_potential=user_data.is_potential,
            potential_score=user_data.potential_score,
            matched_project=user_data.matched_project,
            judgment_time=datetime.now(),
        )
        session.add(user)
        created.append(user_data.name)

    session.commit()

    return success_response(
        data={
            "created": created,
            "created_count": len(created),
            "skipped": skipped,
            "skipped_count": len(skipped),
        },
        message=f"创建 {len(created)} 个用户，跳过 {len(skipped)} 个已存在用户"
    )


# ==================== 查询用户 ====================

@router.get("/users/potential")
def dify_list_potential_users(
    session: SessionDep,
    x_api_key: bool = Depends(verify_dify_api_key),
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """Dify 专用：查询潜在用户列表"""
    query = select(PotentialUser).where(PotentialUser.deleted_at == None)
    query = query.offset(skip).limit(limit)
    users = session.exec(query).all()

    items = [
        {
            "name": u.name,
            "contact_info": u.contact_info,
            "source_content": u.source_content,
            "matched_project": u.matched_project,
            "is_potential": u.is_potential,
            "potential_score": u.potential_score,
        }
        for u in users
    ]

    return success_response(data={"items": items, "total": len(items)})


# ==================== 日报管理 ====================

class DifyDailyReportInput(BaseModel):
    """Dify 日报输入"""
    employee_no: Optional[str] = None  # 员工编号（可选，由Dify传入）
    report_date: str  # 日期，格式：YYYY-MM-DD
    content: str  # 日报内容


@router.post("/daily-report")
def dify_create_daily_report(
    session: SessionDep,
    x_api_key: Optional[bool] = Depends(verify_dify_api_key_optional),
    report_data: DifyDailyReportInput = Body(...),
) -> Any:
    """Dify 专用：创建日报

    支持两种认证方式：
    1. X-Api-Key 认证：系统级调用
    2. employee_no 参数：Dify 带用户身份调用

    输入 JSON 格式：
    {
      "employee_no": "EMP001",  // Dify用户变量
      "report_date": "2024-01-15",
      "content": "今日工作内容..."
    }

    输出 JSON 格式：
    {
      "employee_no": "EMP001",
      "report_date": "2024-01-15",
      "content": "今日工作内容...",
      "created": true
    }
    """
    if not report_data.content:
        raise HTTPException(status_code=400, detail="content 参数必填")

    # 确定员工编号
    employee_no = report_data.employee_no
    
    if not employee_no:
        raise HTTPException(status_code=400, detail="employee_no 参数必填")

    # 根据 employee_no 查找员工
    employee = session.exec(
        select(Employee).where(Employee.employee_no == employee_no)
    ).first()

    if not employee:
        raise HTTPException(status_code=404, detail=f"未找到员工: {employee_no}")

    # 解析日期
    try:
        from datetime import date
        report_date = date.fromisoformat(report_data.report_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="report_date 格式错误，请使用 YYYY-MM-DD 格式")

    # 创建日报
    from app.models import DailyReport
    daily_report = DailyReport(
        employee_id=employee.id,
        report_date=report_date,
        content=report_data.content,
    )
    session.add(daily_report)
    session.commit()
    session.refresh(daily_report)

    return success_response(
        data={
            "employee_no": employee_no,
            "employee_name": employee.name,
            "report_date": str(daily_report.report_date),
            "content": daily_report.content,
            "created": True,
        },
        message="日报创建成功"
    )


# ==================== 用户转化 ====================

class ConvertToIntendedRequest(BaseModel):
    """潜在转意向请求"""
    user_name: str  # 用户姓名（通过姓名查找潜在用户）
    responsible_emp_id: Optional[int] = None  # 负责员工ID
    project_type: str = "singapore"  # 项目类型
    intention_level: str = "medium"  # 意向等级: high, medium, low
    intention_desc: Optional[str] = None  # 意向描述


class ConvertToCustomerRequest(BaseModel):
    """意向转客户请求"""
    user_name: str  # 用户姓名（通过姓名查找意向用户）
    customer_no: str  # 客户编号（必填）
    responsible_emp_id: int  # 负责员工ID（必填）
    contract_date: str  # 签约日期，格式：YYYY-MM-DD（必填）
    contract_amount: Optional[float] = None  # 合同金额


@router.post("/convert/to-intended")
def dify_convert_to_intended(
    session: SessionDep,
    x_api_key: bool = Depends(verify_dify_api_key),
    convert_data: ConvertToIntendedRequest = Body(...),
) -> Any:
    """Dify 专用：将潜在用户转化为意向用户

    输入 JSON 格式：
    {
      "user_name": "张三",
      "responsible_emp_id": 1,  # 可选
      "project_type": "singapore",  # singapore, germany
      "intention_level": "medium",  # high, medium, low
      "intention_desc": "意向描述"  # 可选
    }

    输出 JSON 格式：
    {
      "user_name": "张三",
      "status": "converted",
      "project_type": "singapore",
      "intention_level": "medium"
    }
    """
    if not convert_data.user_name:
        raise HTTPException(status_code=400, detail="user_name 参数必填")

    # 查找潜在用户
    potential_user = session.exec(
        select(PotentialUser).where(
            PotentialUser.name == convert_data.user_name,
            PotentialUser.deleted_at == None
        )
    ).first()

    if not potential_user:
        raise HTTPException(status_code=404, detail=f"未找到用户: {convert_data.user_name}")

    # 创建意向用户
    intended_user = IntendedUser(
        potential_user_id=potential_user.id,
        name=potential_user.name,
        contact_info=potential_user.contact_info or "",
        responsible_emp_id=convert_data.responsible_emp_id or 1,  # 默认员工ID
        project_type=convert_data.project_type,
        intention_level=convert_data.intention_level,
        intention_desc=convert_data.intention_desc,
        status="active",
    )
    session.add(intended_user)

    # 软删除潜在用户
    potential_user.deleted_at = datetime.now()
    session.add(potential_user)

    session.commit()
    session.refresh(intended_user)

    return success_response(
        data={
            "user_name": intended_user.name,
            "status": "converted",
            "project_type": intended_user.project_type,
            "intention_level": intended_user.intention_level,
            "contact_info": intended_user.contact_info,
        },
        message="用户已转化为意向用户"
    )


@router.post("/convert/to-customer")
def dify_convert_to_customer(
    session: SessionDep,
    x_api_key: bool = Depends(verify_dify_api_key),
    convert_data: ConvertToCustomerRequest = Body(...),
) -> Any:
    """Dify 专用：将意向用户转化为客户

    输入 JSON 格式：
    {
      "user_name": "张三",
      "customer_no": "C001",
      "responsible_emp_id": 1,
      "contract_date": "2024-01-01",
      "contract_amount": 50000.0
    }

    输出 JSON 格式：
    {
      "user_name": "张三",
      "customer_no": "C001",
      "status": "converted",
      "contract_date": "2024-01-01",
      "contract_amount": 50000.0
    }
    """
    if not convert_data.user_name:
        raise HTTPException(status_code=400, detail="user_name 参数必填")
    if not convert_data.customer_no:
        raise HTTPException(status_code=400, detail="customer_no 参数必填")
    if not convert_data.responsible_emp_id:
        raise HTTPException(status_code=400, detail="responsible_emp_id 参数必填")
    if not convert_data.contract_date:
        raise HTTPException(status_code=400, detail="contract_date 参数必填")

    # 查找意向用户
    intended_user = session.exec(
        select(IntendedUser).where(
            IntendedUser.name == convert_data.user_name,
            IntendedUser.deleted_at == None
        )
    ).first()

    if not intended_user:
        raise HTTPException(status_code=404, detail=f"未找到意向用户: {convert_data.user_name}")

    # 解析签约日期
    try:
        from datetime import date
        contract_date = date.fromisoformat(convert_data.contract_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="contract_date 格式错误，请使用 YYYY-MM-DD 格式")

    # 创建客户
    customer = Customer(
        intended_user_id=intended_user.id,
        customer_no=convert_data.customer_no,
        name=intended_user.name,
        contact_info=intended_user.contact_info,
        responsible_emp_id=convert_data.responsible_emp_id,
        project_type=intended_user.project_type,
        contract_date=contract_date,
        contract_amount=convert_data.contract_amount,
        status="active",
    )
    session.add(customer)

    # 更新意向用户状态为已转化
    intended_user.status = "converted"
    intended_user.converted_customer_id = None  # 将在 flush 后更新
    session.add(intended_user)

    session.flush()
    intended_user.converted_customer_id = customer.id
    session.add(intended_user)

    session.commit()
    session.refresh(customer)

    return success_response(
        data={
            "user_name": customer.name,
            "customer_no": customer.customer_no,
            "status": "converted",
            "contract_date": str(customer.contract_date),
            "contract_amount": customer.contract_amount,
            "contact_info": customer.contact_info,
        },
        message="用户已转化为客户"
    )
