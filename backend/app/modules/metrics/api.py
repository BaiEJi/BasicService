"""Metrics API 路由。

告警规则 CRUD + 告警事件查询 + 管道状态/控制。
认证：所有端点需 JWT 登录（get_current_user）。
"""

import re

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user
from app.modules.metrics.models import AlertEvent, AlertRule
from app.modules.metrics.schemas import (
    AlertEventListResponse,
    AlertEventResponse,
    AlertRuleCreate,
    AlertRuleListResponse,
    AlertRuleResponse,
    AlertRuleUpdate,
    PipelineScaleRequest,
    PipelineStatsResponse,
    RuleStateResponse,
)
from basic_tool.errors import AppError
from basic_tool.errors.codes import CommonErrors

MAX_PAGE_SIZE = 100

_CONDITION_RE = re.compile(r"^\s*(>=|<=|!=|==|>|<)\s*[\d.]+\s*$")


def _validate_condition(condition: str) -> str:
    """校验条件格式，合法则返回 stripped 值，否则抛 AppError。

    Args:
        condition: 条件字符串，如 '> 80'。

    Returns:
        Stripped condition string.

    Raises:
        AppError: 格式不合法时抛 VALIDATION_ERROR 400。
    """
    if not _CONDITION_RE.match(condition):
        raise AppError("VALIDATION_ERROR", "条件格式错误，应为 运算符+数字，如 '> 80'", 400)
    return condition.strip()

rules_router = APIRouter(prefix="/api/metrics/v1/rules", tags=["metrics-rules"])
events_router = APIRouter(prefix="/api/metrics/v1/events", tags=["metrics-events"])
pipeline_router = APIRouter(prefix="/api/metrics/v1/pipeline", tags=["metrics-pipeline"])


# ============================================================
# Rules CRUD
# ============================================================


@rules_router.get("", response_model=AlertRuleListResponse)
async def list_rules(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=MAX_PAGE_SIZE),
    enabled: bool | None = Query(None),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """列出告警规则（分页）。"""
    base = select(AlertRule)
    count_base = select(func.count()).select_from(AlertRule)
    if enabled is not None:
        base = base.where(AlertRule.enabled == enabled)
        count_base = count_base.where(AlertRule.enabled == enabled)

    total = (await db.execute(count_base)).scalar_one()
    result = await db.execute(
        base.order_by(AlertRule.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rules = result.scalars().all()
    return {"items": rules, "total": total}


@rules_router.post("", response_model=AlertRuleResponse, status_code=201)
async def create_rule(
    data: AlertRuleCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建告警规则。"""
    if not data.name.strip():
        raise AppError("VALIDATION_ERROR", "规则名称不能为空", 400)
    data.condition = _validate_condition(data.condition)

    existing = await db.execute(select(AlertRule).where(AlertRule.name == data.name))
    if existing.scalar_one_or_none() is not None:
        raise CommonErrors.RESOURCE_ALREADY_EXISTS(
            resource="AlertRule", resource_id=data.name
        )

    rule = AlertRule(**data.model_dump())
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


@rules_router.get("/{rule_id}", response_model=AlertRuleResponse)
async def get_rule(
    rule_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取告警规则详情。"""
    result = await db.execute(select(AlertRule).where(AlertRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if rule is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="AlertRule", resource_id=str(rule_id))
    return rule


@rules_router.put("/{rule_id}", response_model=AlertRuleResponse)
async def update_rule(
    rule_id: int,
    data: AlertRuleUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新告警规则。"""
    result = await db.execute(select(AlertRule).where(AlertRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if rule is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="AlertRule", resource_id=str(rule_id))

    update_data = data.model_dump(exclude_unset=True)

    if "name" in update_data:
        if not update_data["name"].strip():
            raise AppError("VALIDATION_ERROR", "规则名称不能为空", 400)
    if "condition" in update_data:
        update_data["condition"] = _validate_condition(update_data["condition"])

    if "name" in update_data and update_data["name"] != rule.name:
        dup = await db.execute(
            select(AlertRule).where(AlertRule.name == update_data["name"])
        )
        if dup.scalar_one_or_none() is not None:
            raise CommonErrors.RESOURCE_ALREADY_EXISTS(
                resource="AlertRule", resource_id=update_data["name"]
            )

    for key, val in update_data.items():
        setattr(rule, key, val)

    await db.commit()
    await db.refresh(rule)
    return rule


@rules_router.delete("/{rule_id}", status_code=204)
async def delete_rule(
    rule_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除告警规则（事件历史保留）。"""
    result = await db.execute(select(AlertRule).where(AlertRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if rule is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="AlertRule", resource_id=str(rule_id))

    await db.delete(rule)
    await db.commit()


@rules_router.patch("/{rule_id}/toggle", response_model=AlertRuleResponse)
async def toggle_rule(
    rule_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """切换规则启用/禁用。"""
    result = await db.execute(select(AlertRule).where(AlertRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if rule is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="AlertRule", resource_id=str(rule_id))

    rule.enabled = not rule.enabled
    await db.commit()
    await db.refresh(rule)
    return rule


@rules_router.get("/{rule_id}/state", response_model=RuleStateResponse)
async def get_rule_state(
    rule_id: int,
    request: Request,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """查询规则当前状态（从内存 AlertEvaluator 获取）。"""
    result = await db.execute(select(AlertRule).where(AlertRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if rule is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="AlertRule", resource_id=str(rule_id))

    alerter = getattr(request.app.state, "alerter", None)
    if alerter is None:
        return {"rule_id": rule.id, "rule_name": rule.name, "state": "ok"}

    from basic_tool.metric_consumer.models import AlertState

    state = alerter.get_state(rule.name)
    return {"rule_id": rule.id, "rule_name": rule.name, "state": state.value}


# ============================================================
# Events
# ============================================================


@events_router.get("", response_model=AlertEventListResponse)
async def list_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=MAX_PAGE_SIZE),
    rule_id: int | None = Query(None),
    state: str | None = Query(None),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """列出告警事件历史（分页 + 筛选）。"""
    base = select(AlertEvent)
    count_base = select(func.count()).select_from(AlertEvent)

    if rule_id is not None:
        base = base.where(AlertEvent.rule_id == rule_id)
        count_base = count_base.where(AlertEvent.rule_id == rule_id)
    if state is not None:
        base = base.where(AlertEvent.state == state)
        count_base = count_base.where(AlertEvent.state == state)

    total = (await db.execute(count_base)).scalar_one()
    result = await db.execute(
        base.order_by(AlertEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    events = result.scalars().all()
    return {"items": events, "total": total}


# ============================================================
# Pipeline
# ============================================================


@pipeline_router.get("/stats", response_model=PipelineStatsResponse)
async def get_pipeline_stats(
    request: Request,
    current_user=Depends(get_current_user),
):
    """获取管道状态快照（producer + consumer）。"""
    producer = getattr(request.app.state, "producer", None)
    consumer = getattr(request.app.state, "consumer", None)

    if producer is not None:
        ps = producer.stats()
        p_depth = ps.queue_depth
        p_cap = ps.queue_capacity
        p_workers = ps.workers
        p_written = ps.total_written
        p_dropped = ps.total_dropped
    else:
        p_depth = p_cap = p_workers = p_written = p_dropped = 0

    if consumer is not None:
        cs = await consumer.stats()
        c_len = cs.stream_length
        c_pending = cs.pending
        c_workers = cs.workers
        c_consumed = cs.total_consumed
        c_acked = cs.total_acked
        c_failed = cs.total_failed
    else:
        c_len = c_pending = c_workers = c_consumed = c_acked = c_failed = 0

    return {
        "producer_queue_depth": p_depth,
        "producer_queue_capacity": p_cap,
        "producer_workers": p_workers,
        "producer_total_written": p_written,
        "producer_total_dropped": p_dropped,
        "consumer_stream_length": c_len,
        "consumer_pending": c_pending,
        "consumer_workers": c_workers,
        "consumer_total_consumed": c_consumed,
        "consumer_total_acked": c_acked,
        "consumer_total_failed": c_failed,
    }


@pipeline_router.post("/scale")
async def scale_pipeline(
    data: PipelineScaleRequest,
    request: Request,
    current_user=Depends(get_current_user),
):
    """运行时调整 producer/consumer worker 数量。"""
    producer = getattr(request.app.state, "producer", None)
    consumer = getattr(request.app.state, "consumer", None)

    if data.producers is not None:
        if producer is None:
            raise AppError("VALIDATION_ERROR", "producer 不可用", 400)
        await producer.scale_workers(data.producers)

    if data.consumers is not None:
        if consumer is None:
            raise AppError("VALIDATION_ERROR", "consumer 不可用", 400)
        await consumer.scale_workers(data.consumers)

    return {"ok": True}
