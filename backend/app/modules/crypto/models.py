"""加密工具数据模型。

定义用户加密保险库记录，用于安全存储 API Key、密码、证书等敏感内容。
"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CryptoVaultRecord(Base):
    """用户加密保险库记录。

    存储用户敏感数据的 Fernet 密文。明文仅由用户自己的 DEK 解密，
    DEK 又被从 api_token 派生的 KEK 保护。
    """

    __tablename__ = "crypto_vault_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    ciphertext: Mapped[str] = mapped_column(String(4096), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )
