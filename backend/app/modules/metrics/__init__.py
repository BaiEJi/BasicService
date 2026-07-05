"""Metrics 模块：指标监控服务。

包含告警规则 CRUD、PromQL 查询代理、预置仪表盘、管道状态/控制。
基于 SDK 的 Producer-Consumer 管道 + VictoriaMetrics 持久化。
"""

from app.modules.metrics.api import (
    events_router,
    pipeline_router,
    rules_router,
)
from app.modules.metrics.dashboard import dashboard_router
from app.modules.metrics.dashboards import dashboards_router, panels_router
from app.modules.metrics.query import query_router

__all__ = [
    "rules_router",
    "events_router",
    "pipeline_router",
    "query_router",
    "dashboard_router",
    "dashboards_router",
    "panels_router",
]
