"""通知发送服务层。

封装邮件发送的核心业务逻辑：构造 SDK Email → 调 sender → 解析 SendResult。
纯函数式服务，DB 落库由 api.py 调用方负责，便于测试。

设计说明：
    sender 实例从 ``request.app.state.email_sender`` 注入（在 lifespan 中由
    SmtpSender / DryRunSender 创建）。本模块不感知具体实现，仅依赖
    SDK 的 EmailSender 抽象。
"""

from __future__ import annotations

import json
from typing import Any

from loguru import logger

from basic_tool.email.models import Email, SendResult
from basic_tool.email.sender import EmailSender
from basic_tool.email.exceptions import SendError


def _parse_recipients(raw: str | None) -> list[str]:
    """将数据库中存储的收件人 JSON 字符串解析为 list。

    Args:
        raw: JSON 字符串（如 '["a@x.com","b@y.com"]'）或 None。

    Returns:
        收件人列表；输入为 None 或解析失败时返回空列表。
    """
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [str(x) for x in data]
    except (json.JSONDecodeError, TypeError):
        pass
    return []


def recipients_to_json(addrs: list[str] | None) -> str | None:
    """将收件人列表序列化为 JSON 字符串用于持久化。

    None 与空列表都存为 None，避免 DB 中出现 '[]' 噪声。

    Args:
        addrs: 收件人列表。

    Returns:
        JSON 字符串或 None。
    """
    if not addrs:
        return None
    return json.dumps(addrs, ensure_ascii=False)


async def send_one_email(
    sender: EmailSender,
    to: list[str],
    subject: str,
    body: str,
    content_type: str = "text/plain",
    cc: list[str] | None = None,
    bcc: list[str] | None = None,
) -> SendResult:
    """通过注入的 sender 发送一封邮件，返回 SDK SendResult。

    SDK ``SmtpSender.send`` 在 SMTP 拒收时返回 ``SendResult(success=False)``
    而非抛异常；仅连接级错误抛 ``SendError``。本函数统一捕获两类失败，
    始终返回 SendResult（连接失败也包装为 success=False），由调用方落库。

    Args:
        sender: SDK EmailSender 实例（SmtpSender / DryRunSender）。
        to: 收件人列表。
        subject: 邮件主题。
        body: 邮件正文。
        content_type: 正文类型。
        cc: 抄送列表，可选。
        bcc: 密送列表，可选。

    Returns:
        SDK SendResult。连接级异常被包装为 ``SendResult(success=False)``。
    """
    email = Email(
        to=to,
        subject=subject,
        body=body,
        content_type=content_type,
        cc=cc,
        bcc=bcc,
    )
    try:
        return await sender.send(email)
    except SendError as e:
        logger.warning(
            "邮件发送连接级失败 | to={} subject={} error={}",
            to,
            subject,
            e,
        )
        return SendResult(
            success=False,
            error=f"connection error: {e}",
            recipient=", ".join(to),
        )
    except Exception as e:  # 兜底：未知异常不向调用方抛出，保证日志可落库
        logger.warning(
            "邮件发送未知异常 | to={} subject={} error={}",
            to,
            subject,
            e,
        )
        return SendResult(
            success=False,
            error=f"unexpected error: {e}",
            recipient=", ".join(to),
        )
