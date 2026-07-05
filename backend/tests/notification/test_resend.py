"""邮件重发测试。"""

import json

import pytest

from app.modules.notification.models import EmailLog

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_resend_creates_new_log(client, admin_token, email_sender, db_session):
    """重发生成新日志，源日志保持不变。"""
    src = EmailLog(
        to_recipients=json.dumps(["origin@example.com"]),
        cc_recipients=json.dumps(["cc@example.com"]),
        subject="origin subject",
        body="origin body",
        content_type="text/html",
        status="failed",
        error="smtp rejected",
        sent_by=1,
    )
    db_session.add(src)
    await db_session.commit()
    await db_session.refresh(src)
    src_id = src.id

    resp = await client.post(
        f"/api/notification/v1/emails/{src_id}/resend",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["id"] != src_id
    assert data["status"] == "sent"
    assert data["subject"] == "origin subject"
    assert data["content_type"] == "text/html"
    assert data["to_recipients"] == ["origin@example.com"]
    assert data["cc_recipients"] == ["cc@example.com"]

    # 源日志未被修改
    await db_session.refresh(src)
    assert src.status == "failed"
    assert src.error == "smtp rejected"


async def test_resend_not_found(client, admin_token, email_sender):
    """源日志不存在返回 404。"""
    resp = await client.post(
        "/api/notification/v1/emails/99999/resend",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 404


async def test_resend_requires_sender(client, admin_token, db_session):
    """未注入 sender 时重发返回 503（不使用 email_sender fixture）。"""
    src = EmailLog(
        to_recipients=json.dumps(["x@example.com"]),
        subject="s",
        body="b",
        status="sent",
        sent_by=1,
    )
    db_session.add(src)
    await db_session.commit()
    await db_session.refresh(src)

    resp = await client.post(
        f"/api/notification/v1/emails/{src.id}/resend",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 503
