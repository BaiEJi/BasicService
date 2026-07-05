"""Storage 数据模型。

定义用户个人文件的 ORM 模型。

设计说明：
    ``storage_key`` 与 ``filename`` 分离：
    - ``storage_key`` 是 SDK 存储中的物理路径（``{user_id}/{uuid}{ext}``），
      生成后不可变，避免重命名时移动物理文件。
    - ``filename`` 是用户可见名（可重命名），同一用户下唯一。

    ``user_id`` 列无外键约束（by design），与 ``users`` 表的引用完整性
    由应用层（deps.py / api.py）负责校验。
"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class File(Base):
    """用户上传的文件元数据。

    storage_key 是 SDK 存储中的物理路径（不可变），
    filename 是用户可见名（可重命名）。两者分离避免：
    - 重命名需移动物理文件
    - 文件名含特殊字符/中文影响文件系统

    Attributes:
        user_id: 所有者用户 ID（无 FK，应用层关联）。
        storage_key: SDK 存储物理路径，格式 ``{user_id}/{uuid}{ext}``。
        filename: 用户可见文件名，同一用户下唯一。
        content_type: MIME 类型（如 ``image/png``），可为 None。
        size: 文件大小（字节）。
        description: 用户自定义描述（可选）。
    """

    __tablename__ = "storage_files"
    __table_args__ = (
        UniqueConstraint("user_id", "filename", name="uq_storage_user_filename"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
