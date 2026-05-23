"""
日志中间件 - 记录所有 HTTP 请求
"""
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging_config import get_access_logger


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """请求日志中间件"""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # 生成请求 ID
        request_id = str(uuid.uuid4())[:8]
        request.state.request_id = request_id
        
        # 记录开始时间
        start_time = time.time()
        
        # 获取请求信息
        method = request.method
        path = request.url.path
        ip_address = request.client.host if request.client else "-"
        user_agent = request.headers.get("user-agent", "-")[:100]
        
        # 尝试获取用户名（从 token）
        username = "anonymous"
        try:
            auth_header = request.headers.get("authorization", "")
            if auth_header.startswith("Bearer "):
                username = "authenticated_user"  # 实际解析 token 的逻辑在 deps.py
        except Exception:
            pass
        
        # 处理请求
        response = None
        error_traceback = "-"
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception as e:
            status_code = 500
            error_traceback = str(e)[:500]
            raise
        finally:
            # 计算耗时
            duration_ms = (time.time() - start_time) * 1000
            
            # 获取响应状态码
            if response:
                status_code = response.status_code
            
            # 记录访问日志
            access_logger = get_access_logger()
            
            if status_code >= 400:
                access_logger.log_error(
                    error_type="HTTP_ERROR",
                    error_message=f"status={status_code}",
                    username=username,
                    path=path,
                    traceback=error_traceback,
                )
            else:
                access_logger.log_request(
                    method=method,
                    path=path,
                    status_code=status_code,
                    username=username,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    duration_ms=duration_ms,
                    request_id=request_id,
                )
            
            # 将请求 ID 添加到响应头
            if response:
                response.headers["X-Request-ID"] = request_id
        
        return response
