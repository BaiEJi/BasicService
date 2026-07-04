"""Metrics 数据模型。

告警规则和告警事件两张表。表命名遵循 BasicServices 约定：metrics_ 前缀。
无外键约束（by design），引用完整性由应用层负责。
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AlertRule(Base):
    """告警规则。

    每条规则定义一个 PromQL 指标表达式、触发条件和持续时间。
    规则名全局唯一（SDK AlertEvaluator 用 name 作为状态机唯一键）。

    Attributes:
        name: 规则名称（唯一，SDK 状态机 key）。
        description: 人类可读描述。
        metric: 监控的 PromQL 表达式（如 ``rate(http_requests_total[5m])``）。
        condition: 触发条件（如 ``> 80``，SDK 支持 ``>=|<=|!=|==|>|<`` + 数字）。
        duration: 持续时间阈值（如 ``5m``，SDK 支持 ``s|m|h|d``）。
        cooldown: 冷却时间（如 ``10m``）。
        enabled: 是否启用。
        severity: 严重级别（``info`` / ``warning`` / ``critical``）。
        channels: 通知渠道（逗号分隔，如 ``log,email``）。
    """

    __tablename__ = "metrics_alert_rules"
    __table_args__ = (
        UniqueConstraint("name", name="uq_metrics_alert_rule_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    metric: Mapped[str] = mapped_column(String(200), nullable=False)
    condition: Mapped[str] = mapped_column(String(20), nullable=False)
    duration: Mapped[str] = mapped_column(String(10), nullable=False, default="5m")
    cooldown: Mapped[str] = mapped_column(String(10), nullable=False, default="10m")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    severity: Mapped[str] = mapped_column(String(10), nullable=False, default="warning")
    channels: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class AlertEvent(Base):
    """告警事件历史。

    每次告警状态机转换（OK→PENDING、PENDING→FIRING、→OK 恢复）产生一条记录。
    rule_name 和 severity 冗余存储，规则删除后历史仍可读。

    Attributes:
        rule_id: 关联的 AlertRule.id（无 FK，应用层级联）。
        rule_name: 规则名（冗余）。
        state: 告警状态（``ok`` / ``pending`` / ``firing``）。
        value: 触发时的指标值。
        threshold: 规则阈值。
        severity: 严重级别（冗余）。
        fired_at: 告警触发时间。
        resolved_at: 告警恢复时间（未恢复时为 None）。
    """

    __tablename__ = "metrics_alert_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    rule_name: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(10), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    threshold: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False, default="warning")
    fired_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
