"""数据分析API路由"""

from typing import Any, Optional, Union
from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel
from app.api.deps import CurrentUser


router = APIRouter(prefix="/analytics", tags=["数据分析"])


class AnalyzeRequest(BaseModel):
    """数据分析请求"""
    question: str  # 用户的问题
    table_hint: Optional[str] = None  # 表名提示（可选）


class DifyQueryFormat(BaseModel):
    """Dify 查询格式"""
    query: dict[str, Any]


class AnalyzeResponse(BaseModel):
    """数据分析响应"""
    success: bool
    sql: Optional[str] = None
    chart_type: Optional[str] = None
    echarts_option: Optional[dict] = None
    chart_html: Optional[str] = None  # ECharts HTML 代码（用于 Dify 直接渲染）
    summary: Optional[str] = None
    row_count: Optional[int] = None
    columns: Optional[list] = None
    data_preview: Optional[list] = None
    error: Optional[str] = None
    hint: Optional[str] = None


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_data(request: AnalyzeRequest, current_user: dict = Depends(CurrentUser)):
    """
    数据分析接口
    
    用户输入自然语言问题，系统自动：
    1. 生成SQL查询
    2. 执行查询
    3. 分析数据特征
    4. 生成ECharts图表配置
    5. 返回图表和总结
    """
    from app.services.analytics import analyze_question
    
    result = analyze_question(
        question=request.question,
        table_hint=request.table_hint
    )
    
    return AnalyzeResponse(**result)


# ==================== Dify 兼容接口 ====================

@router.post("/query", response_model=AnalyzeResponse)
def dify_analyze_query(
    request: Union[AnalyzeRequest, DifyQueryFormat] = Body(...),
):
    """
    Dify 工作流专用接口 - 兼容 Dify 的 query 格式

    Dify 发送格式：
    {
      "query": {
        "args": ["统计各部门人数"],
        "kwargs": {}
      }
    }

    兼容格式（直接传入 question）：
    {
      "question": "统计各部门人数",
      "table_hint": null
    }
    """
    from app.services.analytics import analyze_question

    # 解析不同格式
    if isinstance(request, DifyQueryFormat):
        # Dify query 格式：{"query": {"args": [...], "kwargs": {...}}}
        query_data = request.query
        args = query_data.get("args", [])
        question = args[0] if args else ""
        kwargs = query_data.get("kwargs", {})
        table_hint = kwargs.get("table_hint")
    else:
        # 直接 question 格式
        question = request.question
        table_hint = request.table_hint

    if not question:
        return AnalyzeResponse(
            success=False,
            error="question 参数必填"
        )

    result = analyze_question(
        question=question,
        table_hint=table_hint
    )

    return AnalyzeResponse(**result)
