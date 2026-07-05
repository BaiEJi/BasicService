"""Metrics Pydantic schemas。

请求/响应模型，与前端类型定义对齐。
响应不带 ApiResponse 包装层，直接返回业务对象。
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


# ============================================================
# AlertRule
# ============================================================

Severity = Literal["info", "warning", "critical"]


class AlertRuleCreate(BaseModel):
    """创建告警规则的请求体。"""

    name: str
    description: str | None = None
    metric: str
    condition: str
    duration: str = "5m"
    cooldown: str = "10m"
    enabled: bool = True
    severity: Severity = "warning"
    channels: str | None = None


class AlertRuleUpdate(BaseModel):
    """更新告警规则的请求体。"""

    name: str | None = None
    description: str | None = None
    metric: str | None = None
    condition: str | None = None
    duration: str | None = None
    cooldown: str | None = None
    enabled: bool | None = None
    severity: Severity | None = None
    channels: str | None = None


class AlertRuleResponse(BaseModel):
    """告警规则响应。"""

    id: int
    name: str
    description: str | None
    metric: str
    condition: str
    duration: str
    cooldown: str
    enabled: bool
    severity: str
    channels: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AlertRuleListResponse(BaseModel):
    """告警规则列表响应。"""

    items: list[AlertRuleResponse]
    total: int


# ============================================================
# AlertEvent
# ============================================================


class AlertEventResponse(BaseModel):
    """告警事件响应。"""

    id: int
    rule_id: int
    rule_name: str
    state: str
    value: float
    threshold: float
    severity: str
    fired_at: datetime | None
    resolved_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertEventListResponse(BaseModel):
    """告警事件列表响应。"""

    items: list[AlertEventResponse]
    total: int


# ============================================================
# PromQL Query
# ============================================================


class QueryRequest(BaseModel):
    """PromQL 瞬时查询请求。"""

    query: str


class QueryRangeRequest(BaseModel):
    """PromQL 范围查询请求。"""

    query: str
    start: str
    end: str
    step: str = "1m"


class SeriesData(BaseModel):
    """单条时间序列数据。"""

    metric: dict[str, str]
    values: list[list]


class QueryResponse(BaseModel):
    """PromQL 查询响应。"""

    results: list[SeriesData]


# ============================================================
# Dashboard
# ============================================================


class DashboardOverviewResponse(BaseModel):
    """概览仪表盘响应。"""

    qps: float
    error_rate: float
    avg_latency: float
    active_alerts: int


class DashboardTrendItem(BaseModel):
    """趋势数据点。"""

    timestamp: float
    value: float


class DashboardTrendResponse(BaseModel):
    """趋势响应（多序列）。"""

    series: list[SeriesData]


# ============================================================
# Pipeline
# ============================================================


class PipelineStatsResponse(BaseModel):
    """管道状态响应。"""

    producer_queue_depth: int
    producer_queue_capacity: int
    producer_workers: int
    producer_total_written: int
    producer_total_dropped: int
    consumer_stream_length: int
    consumer_pending: int
    consumer_workers: int
    consumer_total_consumed: int
    consumer_total_acked: int
    consumer_total_failed: int


class PipelineScaleRequest(BaseModel):
    """管道扩缩容请求。"""

    producers: int | None = None
    consumers: int | None = None


# ============================================================
# Rule State
# ============================================================


class RuleStateResponse(BaseModel):
    """规则当前状态响应。"""

    rule_id: int
    rule_name: str
    state: str


# ============================================================
# Dashboard & Panel
# ============================================================

ChartType = Literal["line", "area", "bar", "stat"]


class PanelCreate(BaseModel):
    """创建 Panel 请求。"""

    title: str
    query: str
    chart_type: ChartType = "line"
    position: int = 0


class PanelUpdate(BaseModel):
    """更新 Panel 请求。"""

    title: str | None = None
    query: str | None = None
    chart_type: ChartType | None = None
    position: int | None = None


class PanelResponse(BaseModel):
    """Panel 响应。"""

    id: int
    dashboard_id: int
    title: str
    query: str
    chart_type: str
    position: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DashboardCreate(BaseModel):
    """创建大盘请求。"""

    name: str
    description: str | None = None
    time_range: str = "1h"
    step: str = "1m"


class DashboardUpdate(BaseModel):
    """更新大盘请求。"""

    name: str | None = None
    description: str | None = None
    time_range: str | None = None
    step: str | None = None


class DashboardResponse(BaseModel):
    """大盘响应（不含 panels）。"""

    id: int
    name: str
    description: str | None
    time_range: str
    step: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DashboardDetailResponse(DashboardResponse):
    """大盘详情响应（含 panels 列表）。"""

    panels: list[PanelResponse]
