"""
用户操作日志装饰器
"""
import functools
import time
from typing import Callable, Optional

from fastapi import Request

from app.core.logging_config import get_access_logger


def log_user_action(
    action: str,
    resource: str,
    get_resource_id: Optional[Callable] = None,
):
    """
    用户操作日志装饰器
    
    用法:
    @log_user_action(action="创建", resource="部门")
    def create_department(...):
        ...
    
    @log_user_action(action="删除", resource="员工", get_resource_id=lambda **kwargs: kwargs.get("employee_id"))
    def delete_employee(...):
        ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            access_logger = get_access_logger()
            
            # 获取请求对象
            request = kwargs.get("request") or (args[0] if args and isinstance(args[0], Request) else None)
            
            # 获取用户名
            username = "anonymous"
            ip_address = "-"
            if request and hasattr(request.state, "user"):
                username = getattr(request.state.user, "username", "anonymous")
            if request and request.client:
                ip_address = request.client.host
            
            # 获取资源 ID
            resource_id = "-"
            if get_resource_id:
                resource_id = str(get_resource_id(**kwargs))
            elif kwargs.get("department_id"):
                resource_id = str(kwargs.get("department_id"))
            elif kwargs.get("employee_id"):
                resource_id = str(kwargs.get("employee_id"))
            elif kwargs.get("customer_id"):
                resource_id = str(kwargs.get("customer_id"))
            elif kwargs.get("report_id"):
                resource_id = str(kwargs.get("report_id"))
            elif kwargs.get("user_id"):
                resource_id = str(kwargs.get("user_id"))
            
            # 记录开始
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                
                # 记录成功操作
                access_logger.log_user_action(
                    username=username,
                    action=action,
                    resource=resource,
                    resource_id=resource_id,
                    details="操作成功",
                    ip_address=ip_address,
                )
                
                return result
                
            except Exception as e:
                # 记录失败操作
                access_logger.log_user_action(
                    username=username,
                    action=action,
                    resource=resource,
                    resource_id=resource_id,
                    details=f"操作失败: {str(e)[:100]}",
                    ip_address=ip_address,
                )
                raise
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            access_logger = get_access_logger()
            
            # 获取请求对象
            request = kwargs.get("request") or (args[0] if args and isinstance(args[0], Request) else None)
            
            # 获取用户名
            username = "anonymous"
            ip_address = "-"
            if request and hasattr(request.state, "user"):
                username = getattr(request.state.user, "username", "anonymous")
            if request and request.client:
                ip_address = request.client.host
            
            # 获取资源 ID
            resource_id = "-"
            if get_resource_id:
                resource_id = str(get_resource_id(**kwargs))
            
            try:
                result = func(*args, **kwargs)
                
                access_logger.log_user_action(
                    username=username,
                    action=action,
                    resource=resource,
                    resource_id=resource_id,
                    details="操作成功",
                    ip_address=ip_address,
                )
                
                return result
                
            except Exception as e:
                access_logger.log_user_action(
                    username=username,
                    action=action,
                    resource=resource,
                    resource_id=resource_id,
                    details=f"操作失败: {str(e)[:100]}",
                    ip_address=ip_address,
                )
                raise
        
        # 根据函数类型返回对应的包装器
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    
    return decorator
