"""KV存储数据模型。

定义 Space（用户隔离的键值空间）和 KvEntry（空间内的单条键值记录）
两个 SQLAlchemy ORM 模型。

设计说明：
    ``user_id`` 和 ``space_id`` 列均无外键约束（by design），
    引用完整性由应用层（deps.py / api.py）负责校验。
"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Space(Base):
    """用户拥有的键值空间。

    每个 ``(user_id, name)`` 组合唯一。``user_id`` 列无外键约束，
    与 ``users`` 表的引用完整性由应用层负责。
    """

    __tablename__ = "kvstore_spaces"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_kvstore_space_user_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    visibility: Mapped[str] = mapped_column(
        String(16), default="private", nullable=False
    )
    rate_limit: Mapped[int] = mapped_column(
        Integer, default=100, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class KvEntry(Base):
    """空间内的单条键值记录。

    每个 ``(space_id, key)`` 组合唯一。``space_id`` 列无外键约束，
    与 ``spaces`` 表的引用完整性由应用层负责。
    """

    __tablename__ = "kvstore_kv_entries"
    __table_args__ = (
        UniqueConstraint("space_id", "key", name="uq_kvstore_kv_space_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    space_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    key: Mapped[str] = mapped_column(String(256), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(String(512), nullable=True)
    value_type: Mapped[str] = mapped_column(
        String(16), default="string", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
