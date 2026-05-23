"""用户数据分析API路由 - Dify专用"""

import json
from typing import Any, Optional
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
import jwt
from sqlmodel import Session, select

from app.core import security
from app.core.config import settings
from app.core.db import engine
from app.models import SystemUser, TokenPayload
from app.core.logging_config import logger


router = APIRouter(prefix="/user-analytics", tags=["用户数据分析"])


def get_current_user_from_token(token: str) -> SystemUser:
    """从Token获取当前用户"""
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except Exception:
        raise Exception("无效的凭据")
    
    with Session(engine) as session:
        user = session.exec(
            select(SystemUser).where(SystemUser.email == token_data.sub)
        ).first()
        
        if not user:
            raise Exception("用户不存在")
    
    return user


def extract_question(request_data: Any) -> Optional[str]:
    """从请求数据中提取问题"""
    if not isinstance(request_data, dict):
        if isinstance(request_data, str):
            return request_data
        return None
    
    # 格式1: {"question": "..."}
    if "question" in request_data:
        return request_data["question"]
    
    # 格式2: {"query": {"args": ["..."], "kwargs": {}}}
    if "query" in request_data:
        query = request_data["query"]
        if isinstance(query, dict):
            args = query.get("args", [])
            if isinstance(args, list) and args:
                return args[0]
            if isinstance(args, str):
                return args
        elif isinstance(query, list) and query:
            return query[0]
    
    # 格式3: {"inputs": {"question": "..."}}
    if "inputs" in request_data:
        inputs = request_data["inputs"]
        if isinstance(inputs, dict) and "question" in inputs:
            return inputs["question"]
    
    return None


def authenticate_request(request: Request) -> Optional[SystemUser]:
    """从请求中提取用户认证信息"""
    # 1. 优先检查 Dify API Key
    api_key = request.headers.get("x-api-key") or request.headers.get("X-Api-Key")
    if api_key and settings.DIFY_API_KEY and api_key == settings.DIFY_API_KEY:
        return None  # Dify 系统调用
    
    # 2. 检查 Bearer Token（支持带或不带 Bearer 前缀）
    auth_header = request.headers.get("authorization", "")
    token = None
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    elif auth_header:
        # 如果没有 Bearer 前缀，直接使用整个值作为 token
        token = auth_header
    
    if token:
        try:
            return get_current_user_from_token(token)
        except Exception:
            pass
    
    return None


@router.api_route("/query", methods=["POST"])
async def user_nl2sql(request: Request):
    """
    用户自然语言转SQL查询接口
    支持多种格式：
    1. {"question": "统计各项目类型客户数量"}
    2. {"query": {"args": ["统计各项目类型客户数量"]}}
    3. {"query": ["统计各项目类型客户数量"]}
    4. {"inputs": {"question": "统计各项目类型客户数量"}}
    """
    from app.services.user_analytics import analyze_customer_question

    # 认证
    current_user = authenticate_request(request)
    if not current_user:
        return JSONResponse(
            status_code=401,
            content={"success": False, "error": "请提供有效的认证凭据（Authorization: Bearer <token> 或 X-Api-Key）"}
        )

    try:
        body = await request.body()
        if not body:
            return JSONResponse(
                status_code=422,
                content={"success": False, "error": "请求体不能为空"}
            )
        
        request_data = json.loads(body.decode())
    except json.JSONDecodeError:
        return JSONResponse(
            status_code=422,
            content={"success": False, "error": "无效的JSON格式"}
        )

    question = extract_question(request_data)

    if not question:
        return JSONResponse(
            status_code=422,
            content={"success": False, "error": "无法从请求中提取问题"}
        )

    username = current_user.full_name or current_user.email or "用户"
    logger.info(f"[UserAnalytics] 用户 {username} 查询: {question}")

    # 构建用户上下文用于SQL生成
    user_context = {
        "name": current_user.full_name or "",
        "email": current_user.email or "",
        "employee_no": current_user.employee_no or ""
    }

    result = analyze_customer_question(question=question, current_user=user_context)

    return JSONResponse(content=result)


@router.api_route("/dify-query", methods=["POST"])
async def dify_nl2sql(request: Request):
    """
    Dify 工作流专用接口
    """
    from app.services.user_analytics import analyze_customer_question

    # 认证
    current_user = authenticate_request(request)
    if not current_user:
        return JSONResponse(
            status_code=401,
            content={"success": False, "error": "请提供有效的认证凭据"}
        )

    try:
        body = await request.body()
        if not body:
            return JSONResponse(
                status_code=422,
                content={"success": False, "error": "请求体不能为空"}
            )
        
        request_data = json.loads(body.decode())
    except json.JSONDecodeError:
        return JSONResponse(
            status_code=422,
            content={"success": False, "error": "无效的JSON格式"}
        )

    question = extract_question(request_data)

    if not question:
        return JSONResponse(
            status_code=422,
            content={"success": False, "error": "无法从请求中提取问题"}
        )

    logger.info(f"[UserDifyAnalytics] Dify查询: {question}")

    # 构建用户上下文（如果有认证用户）
    user_context = None
    if current_user:
        user_context = {
            "name": current_user.full_name or "",
            "email": current_user.email or "",
            "employee_no": current_user.employee_no or ""
        }

    result = analyze_customer_question(question=question, current_user=user_context)

    return JSONResponse(content=result)
