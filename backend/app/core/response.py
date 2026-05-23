"""
统一响应类和异常处理
响应格式: {"status": 1, "messages": "...", "datas": [...]}
"""
from typing import Any, Generic, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class ResponseModel(BaseModel, Generic[T]):
    """统一响应模型"""
    status: int = Field(default=1, description="状态码: 1=成功, 0=失败")
    messages: str | list[str] = Field(default="", description="消息")
    datas: T = Field(default=None, description="数据")


class SuccessResponse(ResponseModel):
    """成功响应"""
    status: int = 1
    messages: str = ""


class ErrorResponse(ResponseModel):
    """错误响应"""
    status: int = 0
    messages: str = ""


def success_response(data: Any = None, message: str = "操作成功") -> dict:
    """返回成功响应"""
    return {
        "status": 1,
        "messages": message,
        "datas": data
    }


def error_response(message: str = "操作失败", data: Any = None) -> dict:
    """返回错误响应"""
    return {
        "status": 0,
        "messages": message,
        "datas": data
    }


def list_response(items: list, count: int, message: str = "查询成功") -> dict:
    """返回列表响应（带总数）"""
    return {
        "status": 1,
        "messages": message,
        "datas": {
            "items": items,
            "total": count
        }
    }
