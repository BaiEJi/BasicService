"""Metrics 预置仪表盘聚合。

封装常用 PromQL 查询，提供开箱即用的聚合视图。
"""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request

from app.deps import get_current_user
from app.modules.metrics.schemas import DashboardOverviewResponse, DashboardTrendResponse, SeriesData
from basic_tool.metric_consumer.models import TimeRange

dashboard_router = APIRouter(prefix="/api/metrics/v1/dashboard", tags=["metrics-dashboard"])


def _get_reader(request: Request):
    """从 app.state 获取 MetricsReader。"""
    reader = getattr(request.app.state, "reader", None)
    if reader is None:
        raise HTTPException(status_code=503, detail="Metrics reader 未初始化")
    return reader


@dashboard_router.get("/overview", response_model=DashboardOverviewResponse)
async def get_overview(
    request: Request,
    current_user=Depends(get_current_user),
):
    """获取概览仪表盘数据（QPS、错误率、平均延迟、活跃告警数）。"""
    reader = _get_reader(request)

    qps = 0.0
    error_rate = 0.0
    avg_latency = 0.0

    try:
        results = await reader.query_instant("sum(rate(http_requests_total[5m]))")
        if results and results[0].values:
            qps = float(results[0].values[0][1])
    except Exception:
        pass

    try:
        err_results = await reader.query_instant(
            'sum(rate(http_requests_total{status=~"5.."}[5m]))'
            ' / sum(rate(http_requests_total[5m]))'
        )
        if err_results and err_results[0].values:
            val = float(err_results[0].values[0][1])
            error_rate = val * 100 if val <= 1 else val
    except Exception:
        pass

    try:
        lat_results = await reader.query_instant(
            "avg_over_time(http_request_duration_seconds[5m])"
        )
        if lat_results and lat_results[0].values:
            avg_latency = float(lat_results[0].values[0][1])
    except Exception:
        pass

    active_alerts = 0
    try:
        from sqlalchemy import func, select

        from app.modules.metrics.models import AlertEvent
        from app.database import async_session

        async with async_session() as session:
            result = await session.execute(
                select(func.count(AlertEvent.id)).where(
                    AlertEvent.state == "firing"
                )
            )
            active_alerts = result.scalar_one()
    except Exception:
        pass

    return {
        "qps": qps,
        "error_rate": error_rate,
        "avg_latency": avg_latency,
        "active_alerts": active_alerts,
    }


@dashboard_router.get("/traffic", response_model=DashboardTrendResponse)
async def get_traffic(
    request: Request,
    hours: int = 1,
    current_user=Depends(get_current_user),
):
    """获取请求流量趋势（按 module 分组）。"""
    reader = _get_reader(request)

    end = datetime.now()
    start = end - timedelta(hours=hours)
    time_range = TimeRange(start=start, end=end, step=f"{max(1, hours * 60 // 60)}m")

    try:
        results = await reader.query_range(
            "sum(rate(http_requests_total[5m])) by (module)", time_range
        )
    except Exception:
        results = []

    return {"series": [SeriesData(metric=r.metric, values=r.values) for r in results]}


@dashboard_router.get("/latency", response_model=DashboardTrendResponse)
async def get_latency(
    request: Request,
    hours: int = 1,
    current_user=Depends(get_current_user),
):
    """获取响应延迟趋势。"""
    reader = _get_reader(request)

    end = datetime.now()
    start = end - timedelta(hours=hours)
    time_range = TimeRange(start=start, end=end, step="1m")

    try:
        results = await reader.query_range(
            "avg_over_time(http_request_duration_seconds[5m])", time_range
        )
    except Exception:
        results = []

    return {"series": [SeriesData(metric=r.metric, values=r.values) for r in results]}
