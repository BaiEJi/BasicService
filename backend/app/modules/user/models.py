"""用户数据模型。

定义 SQLAlchemy ORM 模型，包含认证凭据、角色、状态和扩展信息。
"""

import secrets
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _generate_token() -> str:
    """生成 32 字节随机 API token。"""
    return secrets.token_urlsafe(32)


class User(Base):
    """应用用户。

    存储认证凭据、角色（admin/user）、状态（active/disabled）和扩展信息。
    ``api_token`` 用于外部 API 调用标识，可重新生成。
    不声明外键关系；与 spaces 的引用完整性在应用层维护。
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    api_token: Mapped[str] = mapped_column(
        String(64), unique=True, default=_generate_token, nullable=False, index=True
    )
    crypto_dek: Mapped[str | None] = mapped_column(
        String(512), nullable=True, default=None
    )
    crypto_salt: Mapped[str | None] = mapped_column(
        String(64), nullable=True, default=None
    )
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    avatar: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )
