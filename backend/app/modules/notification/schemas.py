"""通知发送 Pydantic schemas。

请求/响应模型，与前端类型定义对齐。
响应直接返回业务对象，无 ApiResponse 包装层。
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ContentType = Literal["text/plain", "text/html"]
EmailStatus = Literal["pending", "sent", "failed"]


class EmailSendRequest(BaseModel):
    """发送邮件请求。

    使用 ``Field(min_length=1)`` 校验必填字段，避免在自定义
    ``field_validator`` 中抛 ``ValueError`` 导致 SDK 全局异常处理器
    无法序列化错误上下文（ValueError 实例非 JSON 可序列化）。

    Attributes:
        to: 收件人邮箱列表（至少 1 个）。
        cc: 抄送列表，可选。
        bcc: 密送列表，可选。
        subject: 邮件主题（非空）。
        body: 邮件正文。
        content_type: 正文类型，默认 text/plain。
    """

    to: list[str] = Field(min_length=1)
    cc: list[str] | None = None
    bcc: list[str] | None = None
    subject: str = Field(min_length=1)
    body: str = Field(min_length=1)
    content_type: ContentType = "text/plain"


class EmailLogResponse(BaseModel):
    """邮件发送日志响应。

    收件人列表字段从后端 JSON 字符串解析为 list[str]。
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    to_recipients: list[str]
    cc_recipients: list[str] | None = None
    bcc_recipients: list[str] | None = None
    subject: str
    body: str
    content_type: str
    status: str
    message_id: str | None = None
    error: str | None = None
    sent_by: int
    sent_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class EmailListResponse(BaseModel):
    """邮件日志列表响应。"""

    items: list[EmailLogResponse]
    total: int
