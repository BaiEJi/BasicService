"""notification 模块模型测试。"""

import pytest

from app.modules.notification.models import EmailLog

pytestmark = pytest.mark.asyncio


async def test_email_log_defaults(db_session):
    """默认值：status=pending, content_type=text/plain。"""
    log = EmailLog(
        to_recipients='["a@x.com"]',
        subject="hi",
        body="hello",
        sent_by=1,
    )
    db_session.add(log)
    await db_session.commit()
    await db_session.refresh(log)

    assert log.status == "pending"
    assert log.content_type == "text/plain"
    assert log.message_id is None
    assert log.error is None
    assert log.sent_at is None
    assert log.cc_recipients is None
    assert log.bcc_recipients is None
    assert log.created_at is not None


async def test_email_log_persists_failed_state(db_session):
    """failed 状态与 error 字段可正确持久化。"""
    log = EmailLog(
        to_recipients='["a@x.com"]',
        subject="hi",
        body="hello",
        content_type="text/html",
        status="failed",
        error="connection refused",
        sent_by=2,
    )
    db_session.add(log)
    await db_session.commit()
    await db_session.refresh(log)

    assert log.status == "failed"
    assert log.error == "connection refused"
    assert log.content_type == "text/html"
