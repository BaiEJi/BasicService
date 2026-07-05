"""通知发送 API 路由（邮件 CRUD + 发送 + 重发）。

认证：所有端点需 JWT 登录（get_current_user）。
落库策略：发送前先写 ``pending`` 日志 → 调 sender → 据结果更新
``sent`` / ``failed``，确保任何状态都有审计记录。
"""

import json
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user, require_admin
from app.modules.notification.models import EmailLog
from app.modules.notification.schemas import (
    EmailListResponse,
    EmailLogResponse,
    EmailSendRequest,
)
from app.modules.notification.services import (
    recipients_to_json,
    send_one_email,
)
from basic_tool.errors.codes import CommonErrors

MAX_PAGE_SIZE = 100


emails_router = APIRouter(
    prefix="/api/notification/v1/emails",
    tags=["notification-emails"],
)


def _get_sender(request: Request):
    """从 app.state 获取 EmailSender 实例。

    Raises:
        AppError(503): sender 未初始化（lifespan 未启动）。
    """
    sender = getattr(request.app.state, "email_sender", None)
    if sender is None:
        raise CommonErrors.SERVICE_UNAVAILABLE()
    return sender


def _to_response(log: EmailLog) -> EmailLogResponse:
    """将 ORM EmailLog 转换为响应模型（解析 JSON 收件人字段）。"""
    import json as _json

    def _parse(raw: str | None) -> list[str] | None:
        if not raw:
            return None
        try:
            data = _json.loads(raw)
            return [str(x) for x in data] if isinstance(data, list) else None
        except (ValueError, TypeError):
            return None

    return EmailLogResponse(
        id=log.id,
        to_recipients=_parse(log.to_recipients) or [],
        cc_recipients=_parse(log.cc_recipients),
        bcc_recipients=_parse(log.bcc_recipients),
        subject=log.subject,
        body=log.body,
        content_type=log.content_type,
        status=log.status,
        message_id=log.message_id,
        error=log.error,
        sent_by=log.sent_by,
        sent_at=log.sent_at,
        created_at=log.created_at,
        updated_at=log.updated_at,
    )


# ============================================================
# 发送
# ============================================================


@emails_router.post("", response_model=EmailLogResponse, status_code=201)
async def send_email(
    data: EmailSendRequest,
    request: Request,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmailLogResponse:
    """发送一封邮件，并落库一条发送日志。

    流程：
        1. 写入 ``pending`` 日志并 flush 拿到 id。
        2. 调 ``send_one_email``（SmtpSender / DryRunSender）。
        3. 据结果更新 status / message_id / error / sent_at。
        4. commit 后返回完整日志。

    Args:
        data: EmailSendRequest payload。
        request: FastAPI 请求对象，用于获取 app.state.email_sender。
        current_user: 当前已认证用户（发送者）。
        db: 异步数据库会话。

    Returns:
        EmailLogResponse，含最终状态。
    """
    sender = _get_sender(request)

    log = EmailLog(
        to_recipients=recipients_to_json(data.to) or "[]",
        cc_recipients=recipients_to_json(data.cc),
        bcc_recipients=recipients_to_json(data.bcc),
        subject=data.subject,
        body=data.body,
        content_type=data.content_type,
        status="pending",
        sent_by=current_user.id,
    )
    db.add(log)
    await db.flush()

    result = await send_one_email(
        sender,
        to=data.to,
        subject=data.subject,
        body=data.body,
        content_type=data.content_type,
        cc=data.cc,
        bcc=data.bcc,
    )

    log.status = "sent" if result.success else "failed"
    log.message_id = result.message_id or None
    log.error = result.error or None
    log.sent_at = datetime.now() if result.success else None
    await db.commit()
    await db.refresh(log)

    logger.info(
        "发送邮件 | user_id={} email_log_id={} status={} to={}",
        current_user.id,
        log.id,
        log.status,
        data.to,
    )
    return _to_response(log)


# ============================================================
# 列表 / 详情
# ============================================================


@emails_router.get("", response_model=EmailListResponse)
async def list_emails(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=MAX_PAGE_SIZE),
    status: str | None = Query(None, description="按发送状态过滤"),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmailListResponse:
    """列出邮件发送日志（分页 + status 筛选，时间倒序）。

    Args:
        page: 页码（从 1 开始）。
        page_size: 每页数量（1-100）。
        status: 可选状态过滤（pending/sent/failed）。
        current_user: 当前已认证用户（仅用于鉴权）。
        db: 异步数据库会话。

    Returns:
        EmailListResponse，items 按 created_at 倒序。
    """
    base = select(EmailLog)
    count_base = select(func.count()).select_from(EmailLog)
    if status:
        base = base.where(EmailLog.status == status)
        count_base = count_base.where(EmailLog.status == status)

    total = (await db.execute(count_base)).scalar_one()
    result = await db.execute(
        base.order_by(EmailLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [_to_response(log) for log in result.scalars().all()]
    return EmailListResponse(items=items, total=total)


@emails_router.get("/{email_id}", response_model=EmailLogResponse)
async def get_email(
    email_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmailLogResponse:
    """获取单条邮件日志详情。

    Args:
        email_id: 日志 ID。
        current_user: 当前已认证用户。
        db: 异步数据库会话。

    Raises:
        AppError(404): 日志不存在。
    """
    result = await db.execute(select(EmailLog).where(EmailLog.id == email_id))
    log = result.scalar_one_or_none()
    if log is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="EmailLog", resource_id=email_id
        )
    return _to_response(log)


# ============================================================
# 重发
# ============================================================


@emails_router.post("/{email_id}/resend", response_model=EmailLogResponse, status_code=201)
async def resend_email(
    email_id: int,
    request: Request,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmailLogResponse:
    """基于已有日志重发一封邮件（生成新日志，不修改原日志）。

    复用原日志的收件人 / 主题 / 正文 / 类型；重发者记为当前用户。

    Args:
        email_id: 源日志 ID。
        request: FastAPI 请求对象。
        current_user: 当前已认证用户。
        db: 异步数据库会话。

    Raises:
        AppError(404): 源日志不存在。
    """
    sender = _get_sender(request)

    result = await db.execute(select(EmailLog).where(EmailLog.id == email_id))
    src = result.scalar_one_or_none()
    if src is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="EmailLog", resource_id=email_id
        )

    def _parse(raw: str | None) -> list[str]:
        if not raw:
            return []
        try:
            data = json.loads(raw)
            return [str(x) for x in data] if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    to = _parse(src.to_recipients)
    cc = _parse(src.cc_recipients) or None
    bcc = _parse(src.bcc_recipients) or None

    new_log = EmailLog(
        to_recipients=src.to_recipients,
        cc_recipients=src.cc_recipients,
        bcc_recipients=src.bcc_recipients,
        subject=src.subject,
        body=src.body,
        content_type=src.content_type,
        status="pending",
        sent_by=current_user.id,
    )
    db.add(new_log)
    await db.flush()

    result_send = await send_one_email(
        sender,
        to=to,
        subject=src.subject,
        body=src.body,
        content_type=src.content_type,
        cc=cc,
        bcc=bcc,
    )

    new_log.status = "sent" if result_send.success else "failed"
    new_log.message_id = result_send.message_id or None
    new_log.error = result_send.error or None
    new_log.sent_at = datetime.now() if result_send.success else None
    await db.commit()
    await db.refresh(new_log)

    logger.info(
        "重发邮件 | user_id={} source_id={} new_log_id={} status={}",
        current_user.id,
        email_id,
        new_log.id,
        new_log.status,
    )
    return _to_response(new_log)


# ============================================================
# 删除（仅 admin）
# ============================================================


@emails_router.delete("/{email_id}", status_code=204)
async def delete_email(
    email_id: int,
    admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> None:
    """删除邮件日志（仅 admin）。

    Args:
        email_id: 日志 ID。
        admin: 由 require_admin 注入的管理员。
        db: 异步数据库会话。

    Raises:
        AppError(404): 日志不存在。
        AppError(403): 非管理员。
    """
    result = await db.execute(select(EmailLog).where(EmailLog.id == email_id))
    log = result.scalar_one_or_none()
    if log is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="EmailLog", resource_id=email_id
        )
    await db.delete(log)
    await db.commit()
    logger.info(
        "删除邮件日志 | operator_id={} email_log_id={}", admin.id, email_id
    )
