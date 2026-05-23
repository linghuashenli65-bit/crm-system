"""
自定义异常类
"""
from fastapi import HTTPException


class BusinessException(HTTPException):
    """业务异常基类"""
    def __init__(self, message: str = "业务处理错误", status_code: int = 400):
        super().__init__(
            status_code=status_code,
            detail={
                "status": 0,
                "messages": message,
                "datas": None
            }
        )


class NotFoundException(BusinessException):
    """资源不存在"""
    def __init__(self, message: str = "资源不存在"):
        super().__init__(message=message, status_code=404)


class UnauthorizedException(BusinessException):
    """未授权"""
    def __init__(self, message: str = "未授权访问"):
        super().__init__(message=message, status_code=401)


class ForbiddenException(BusinessException):
    """禁止访问"""
    def __init__(self, message: str = "禁止访问"):
        super().__init__(message=message, status_code=403)


class ValidationException(BusinessException):
    """数据验证失败"""
    def __init__(self, message: str = "数据验证失败"):
        super().__init__(message=message, status_code=422)


class DuplicateException(BusinessException):
    """数据重复"""
    def __init__(self, message: str = "数据已存在"):
        super().__init__(message=message, status_code=400)
