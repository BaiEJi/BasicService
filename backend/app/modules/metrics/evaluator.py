"""Metrics 告警评估循环。

定时遍历所有 enabled 规则，用 MetricsReader 拉当前值，
调 SDK AlertEvaluator 评估状态机，持久化事件到 PG。
"""

import asyncio

from datetime import datetime
from decimal import Decimal
from loguru import logger
from sqlalchemy import select

from app.database import async_session
from app.modules.metrics.models import AlertEvent, AlertRule
from basic_tool.metric_consumer.models import AlertRule as SdkAlertRule


def _rule_to_sdk(rule: AlertRule) -> SdkAlertRule:
    """将 ORM AlertRule 转为 SDK AlertRule。"""
    return SdkAlertRule(
        name=rule.name,
        metric=rule.metric,
        condition=rule.condition,
        duration=rule.duration,
        cooldown=rule.cooldown,
    )


async def _save_event(session, rule: AlertRule, event) -> None:
    """将 SDK AlertEvent 持久化到 PG。"""
    db_event = AlertEvent(
        rule_id=rule.id,
        rule_name=rule.name,
        state=event.state.value,
        value=Decimal(str(event.value)),
        threshold=Decimal(str(event.threshold)),
        severity=rule.severity,
        fired_at=event.fired_at,
        resolved_at=event.resolved_at,
    )
    session.add(db_event)


async def run_evaluation(alerter, reader) -> None:
    """执行一轮告警评估。

    Args:
        alerter: SDK AlertEvaluator 实例。
        reader: SDK MetricsReader 实例（已 init）。
    """
    async with async_session() as session:
        result = await session.execute(
            select(AlertRule).where(AlertRule.enabled == True)  # noqa: E712
        )
        rules = result.scalars().all()

        for rule in rules:
            try:
                results = await reader.query_instant(rule.metric)
                if not results or not results[0].values:
                    continue

                current_value = float(results[0].values[0][1])

                sdk_rule = _rule_to_sdk(rule)
                event = alerter.evaluate(sdk_rule, current_value, datetime.now())

                if event is not None:
                    await _save_event(session, rule, event)
                    logger.info(
                        "告警事件 | rule={} state={} value={}",
                        rule.name,
                        event.state.value,
                        current_value,
                    )
            except Exception:
                logger.warning(
                    "规则评估异常 | rule={}", rule.name, exc_info=True
                )

        await session.commit()


async def alert_eval_loop(alerter, reader, interval: float) -> None:
    """告警评估主循环。

    Args:
        alerter: SDK AlertEvaluator 实例。
        reader: SDK MetricsReader 实例（已 init）。
        interval: 评估间隔（秒）。
    """
    logger.info("告警评估循环已启动 | interval={}s", interval)
    while True:
        await asyncio.sleep(interval)
        try:
            await run_evaluation(alerter, reader)
        except Exception:
            logger.warning("告警评估循环异常", exc_info=True)
