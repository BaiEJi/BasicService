"""Metrics PromQL 查询代理。

封装 SDK MetricsReader，透传 PromQL 查询给前端。
"""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request

from app.deps import get_current_user
from app.modules.metrics.schemas import (
    QueryRangeRequest,
    QueryRequest,
    QueryResponse,
    SeriesData,
)
from basic_tool.metrics.models import TimeRange

query_router = APIRouter(prefix="/api/metrics/v1", tags=["metrics-query"])


def _get_reader(request: Request):
    """从 app.state 获取 MetricsReader。"""
    reader = getattr(request.app.state, "reader", None)
    if reader is None:
        raise HTTPException(status_code=503, detail="Metrics reader 未初始化")
    return reader


@query_router.post("/query", response_model=QueryResponse)
async def query_instant(
    data: QueryRequest,
    request: Request,
    current_user=Depends(get_current_user),
):
    """执行 PromQL 瞬时查询。"""
    reader = _get_reader(request)
    results = await reader.query_instant(data.query)
    return {"results": [SeriesData(metric=r.metric, values=r.values) for r in results]}


@query_router.post("/query_range", response_model=QueryResponse)
async def query_range(
    data: QueryRangeRequest,
    request: Request,
    current_user=Depends(get_current_user),
):
    """执行 PromQL 范围查询。"""
    reader = _get_reader(request)

    try:
        start_dt = datetime.fromisoformat(data.start)
        end_dt = datetime.fromisoformat(data.end)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="start/end 格式错误，应为 ISO 8601（如 2024-07-04T12:00:00）",
        )

    time_range = TimeRange(start=start_dt, end=end_dt, step=data.step)
    results = await reader.query_range(data.query, time_range)
    return {"results": [SeriesData(metric=r.metric, values=r.values) for r in results]}


@query_router.get("/labels/{label}/values")
async def label_values(
    label: str,
    request: Request,
    current_user=Depends(get_current_user),
):
    """查询指定 label 的所有可选值。"""
    reader = _get_reader(request)
    values = await reader.label_values(label)
    return {"values": values}


@query_router.get("/metric_names")
async def metric_names(
    request: Request,
    current_user=Depends(get_current_user),
):
    """获取所有指标名（内部调 label_values(\"__name__\")）。"""
    reader = _get_reader(request)
    values = await reader.label_values("__name__")
    return {"values": values}
