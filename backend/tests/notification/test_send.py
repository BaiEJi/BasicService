"""邮件发送端到端测试（DryRunSender 路径）。"""

import pytest

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ============================================================
# 发送
# ============================================================


async def test_send_email_success(client, admin_token, email_sender):
    """DryRunSender 路径下，发送返回 status=sent，message_id 以 dry-run 开头。"""
    resp = await client.post(
        "/api/notification/v1/emails",
        json={
            "to": ["alice@example.com", "bob@example.com"],
            "subject": "Test Subject",
            "body": "Hello world",
            "content_type": "text/plain",
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["status"] == "sent"
    assert data["message_id"].startswith("dry-run-")
    assert data["error"] is None
    assert data["to_recipients"] == ["alice@example.com", "bob@example.com"]
    assert data["sent_at"] is not None
    assert isinstance(data["id"], int)

    # DryRunSender 已记录这封邮件
    assert email_sender.sent_count == 1
    assert email_sender.sent_emails[0].subject == "Test Subject"


async def test_send_email_with_cc_bcc(client, admin_token, email_sender):
    """cc / bcc 落库并能在响应中正确解析回列表。"""
    resp = await client.post(
        "/api/notification/v1/emails",
        json={
            "to": ["to@example.com"],
            "cc": ["cc@example.com"],
            "bcc": ["bcc@example.com"],
            "subject": "With copies",
            "body": "<h1>hi</h1>",
            "content_type": "text/html",
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["cc_recipients"] == ["cc@example.com"]
    assert data["bcc_recipients"] == ["bcc@example.com"]
    assert data["content_type"] == "text/html"


async def test_send_email_default_content_type(client, admin_token, email_sender):
    """未传 content_type 时默认 text/plain。"""
    resp = await client.post(
        "/api/notification/v1/emails",
        json={"to": ["x@example.com"], "subject": "s", "body": "b"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    assert resp.json()["content_type"] == "text/plain"


async def test_send_email_requires_auth(client):
    """未认证返回 401。"""
    resp = await client.post(
        "/api/notification/v1/emails",
        json={"to": ["x@example.com"], "subject": "s", "body": "b"},
    )
    assert resp.status_code == 401


async def test_send_email_empty_recipients(client, admin_token, email_sender):
    """空收件人列表返回 422。"""
    resp = await client.post(
        "/api/notification/v1/emails",
        json={"to": [], "subject": "s", "body": "b"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


async def test_send_email_empty_subject(client, admin_token, email_sender):
    """空主题返回 422。"""
    resp = await client.post(
        "/api/notification/v1/emails",
        json={"to": ["x@example.com"], "subject": "", "body": "b"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


async def test_send_email_sender_unavailable(client, admin_token, db_session):
    """app.state.email_sender 未设置时返回 503（不使用 email_sender fixture）。"""
    # 注意：此用例不依赖 email_sender fixture，因此 app.state.email_sender 缺失
    resp = await client.post(
        "/api/notification/v1/emails",
        json={"to": ["x@example.com"], "subject": "s", "body": "b"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 503
