"""
全局异常处理器
"""
from typing import Any
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.response import error_response
from app.core.logging_config import logger, get_access_logger


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """HTTP异常处理"""
    # 记录错误日志
    access_logger = get_access_logger()
    access_logger.log_error(
        error_type="HTTPException",
        error_message=str(exc.detail),
        username="anonymous",
        path=str(request.url.path),
    )

    # 手动添加 CORS 头
    origin = request.headers.get("origin", "")
    headers = {}
    if origin:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"

    if isinstance(exc.detail, dict) and "status" in exc.detail:
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.detail,
            headers=headers,
        )

    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(message=str(exc.detail) if exc.detail else "请求错误"),
        headers=headers,
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """请求验证异常处理"""
    errors = exc.errors()
    error_messages = []
    for error in errors:
        loc = " -> ".join(str(l) for l in error["loc"])
        error_messages.append(f"{loc}: {error['msg']}")
    
    # 记录验证错误日志
    access_logger = get_access_logger()
    access_logger.log_error(
        error_type="ValidationError",
        error_message="; ".join(error_messages[:3]),  # 只记录前3个
        path=str(request.url.path),
    )
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=error_response(
            message="数据验证失败",
            data=error_messages
        )
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """通用异常处理"""
    # 记录完整错误日志
    import traceback
    access_logger = get_access_logger()
    access_logger.log_error(
        error_type=type(exc).__name__,
        error_message=str(exc),
        path=str(request.url.path),
        traceback=traceback.format_exc()[:500],
    )
    
    logger.exception(f"Unhandled exception: {exc}")

    # 手动添加 CORS 头，避免异常响应被浏览器拦截
    origin = request.headers.get("origin", "")
    headers = {}
    if origin:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response(message="服务器内部错误，请稍后重试"),
        headers=headers,
    )
