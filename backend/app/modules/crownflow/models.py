"""CrownFlow 数据模型。

会员订阅管理系统，包含分类、会员、订阅记录三张表。

表命名遵循 BasicServices 约定：crownflow_ 前缀。
无外键约束（by design），引用完整性由应用层负责。
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Category(Base):
    """会员分类。

    每个分类有名称、emoji 图标和颜色。
    分类名全局唯一，删除时若有关联会员则拒绝。
    """

    __tablename__ = "crownflow_categories"
    __table_args__ = (
        UniqueConstraint("name", name="uq_crownflow_category_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    icon: Mapped[str | None] = mapped_column(String(10), nullable=True)
    color: Mapped[str | None] = mapped_column(String(7), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # 反向关系：该分类下的所有会员
    members: Mapped[list["Member"]] = relationship(
        "Member",
        primaryjoin="Category.id == foreign(Member.category_id)",
        viewonly=True,
        overlaps="category",
    )


class Member(Base):
    """会员主表。

    存储会员基本信息，订阅字段已拆分到 Subscription 表。
    一个会员可有多条订阅记录（支持多次续费）。
    """

    __tablename__ = "crownflow_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reminder_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # 关系：所属分类（无 FK 约束，仅 ORM 层关联）
    category: Mapped[Category | None] = relationship(
        "Category",
        primaryjoin="foreign(Member.category_id) == Category.id",
        viewonly=True,
        overlaps="members",
    )
    # 关系：会员的所有订阅记录
    subscriptions: Mapped[list["Subscription"]] = relationship(
        "Subscription",
        primaryjoin="Member.id == foreign(Subscription.member_id)",
        viewonly=True,
    )


class Subscription(Base):
    """订阅记录（每次续费产生一条）。

    日期用 String(10) 存储（YYYY-MM-DD 格式），
    字符串字典序恰好等价于时序比较。
    """

    __tablename__ = "crownflow_subscriptions"
    __table_args__ = (
        UniqueConstraint("member_id", "level", "start_date", name="uq_crownflow_sub_member_level_start"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    level: Mapped[str | None] = mapped_column(String(50), nullable=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="CNY", nullable=False)
    billing_cycle: Mapped[str] = mapped_column(String(20), nullable=False)
    custom_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    end_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    channel: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # 关系：所属会员（无 FK 约束，仅 ORM 层关联）
    member: Mapped[Member | None] = relationship(
        "Member",
        primaryjoin="foreign(Subscription.member_id) == Member.id",
        viewonly=True,
        overlaps="subscriptions",
    )
