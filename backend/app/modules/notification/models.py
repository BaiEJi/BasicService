"""通知发送数据模型。

定义 EmailLog（邮件发送日志）ORM 模型。

设计说明：
    ``sent_by`` 与 ``users.id`` 无外键约束（by design），引用完整性
    由应用层（api.py 通过 get_current_user 注入 user.id）负责。
    收件人列表以 JSON 字符串持久化，简化跨字段查询成本。
"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class EmailLog(Base):
    """邮件发送日志。

    每次发送（含重发）产生一条独立记录，状态从 ``pending`` 流转到
    ``sent`` 或 ``failed``。失败时 ``error`` 字段记录原因，便于审计
    和后续人工重发。

    Attributes:
        to_recipients: 收件人列表的 JSON 字符串（如 '["a@x.com"]'）。
        cc_recipients: 抄送列表的 JSON 字符串，可空。
        bcc_recipients: 密送列表的 JSON 字符串，可空。
        subject: 邮件主题。
        body: 邮件正文（纯文本或 HTML）。
        content_type: 正文类型，``text/plain`` 或 ``text/html``。
        status: 发送状态，``pending`` / ``sent`` / ``failed``。
        message_id: SMTP 返回的 Message-ID（成功时）。
        error: 失败原因（失败时）。
        sent_by: 发送者 user_id（无 FK，应用层校验）。
        sent_at: 实际发送时间（成功时）。
    """

    __tablename__ = "notification_email_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    to_recipients: Mapped[str] = mapped_column(Text, nullable=False)
    cc_recipients: Mapped[str | None] = mapped_column(Text, nullable=True)
    bcc_recipients: Mapped[str | None] = mapped_column(Text, nullable=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(
        String(20), default="text/plain", nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(10), default="pending", nullable=False, index=True
    )
    message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_by: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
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
