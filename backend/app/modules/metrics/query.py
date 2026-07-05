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
from basic_tool.metric_consumer.models import TimeRange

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


@query_router.get("/labels")
async def all_labels(
    request: Request,
    current_user=Depends(get_current_user),
):
    """获取所有标签名列表（VM GET /api/v1/labels）。

    返回示例: {\"values\": [\"__name__\", \"method\", \"path\", \"status\"]}
    """
    reader = _get_reader(request)
    try:
        resp = await reader.client.get("/api/v1/labels")
        resp.raise_for_status()
        data = resp.json()
        return {"values": data.get("data", [])}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"VM 查询失败: {e}")


@query_router.get("/metrics/{metric_name}/series")
async def metric_series(
    metric_name: str,
    request: Request,
    current_user=Depends(get_current_user),
):
    """查询某指标的所有序列（完整标签组合，VM GET /api/v1/series）。

    Args:
        metric_name: 指标名（如 http_requests_total）。

    Returns:
        {\"series\": [{\"__name__\": \"...\", \"method\": \"GET\", ...}, ...]}
    """
    reader = _get_reader(request)
    try:
        resp = await reader.client.get(
            "/api/v1/series", params={"match[]": metric_name}
        )
        resp.raise_for_status()
        data = resp.json()
        return {"series": data.get("data", [])}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"VM 查询失败: {e}")


@query_router.get("/metrics/{metric_name}/value")
async def metric_current_value(
    metric_name: str,
    request: Request,
    current_user=Depends(get_current_user),
):
    """查询某指标的当前瞬时值（每个序列一条）。

    Args:
        metric_name: 指标名。

    Returns:
        {\"results\": [{\"metric\": {...}, \"value\": [ts, \"val\"]}, ...]}
    """
    reader = _get_reader(request)
    try:
        resp = await reader.client.get(
            "/api/v1/query", params={"query": metric_name, "time": "now"}
        )
        resp.raise_for_status()
        data = resp.json()
        results = []
        for item in data.get("data", {}).get("result", []):
            results.append({
                "metric": item.get("metric", {}),
                "value": item.get("value", []),
            })
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"VM 查询失败: {e}")


@query_router.get("/metrics/{metric_name}/labels")
async def metric_label_keys(
    metric_name: str,
    request: Request,
    current_user=Depends(get_current_user),
):
    """查询某指标有哪些标签键（基于 series 元数据推导）。

    Args:
        metric_name: 指标名。

    Returns:
        {\"values\": [\"method\", \"path\", \"status\"]}
    """
    reader = _get_reader(request)
    try:
        resp = await reader.client.get(
            "/api/v1/series", params={"match[]": metric_name}
        )
        resp.raise_for_status()
        data = resp.json()
        label_keys: set[str] = set()
        for series in data.get("data", []):
            for k in series.keys():
                if k != "__name__":
                    label_keys.add(k)
        return {"values": sorted(label_keys)}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"VM 查询失败: {e}")
