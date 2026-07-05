"""邮件日志列表 / 详情测试。"""

import json

import pytest

from app.modules.notification.models import EmailLog

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _seed(db_session, count: int, status: str = "sent") -> list[EmailLog]:
    """批量写入日志，返回 ORM 列表。"""
    logs = []
    for i in range(count):
        log = EmailLog(
            to_recipients=json.dumps([f"user{i}@example.com"]),
            subject=f"subj-{i}",
            body=f"body-{i}",
            status=status,
            sent_by=1,
        )
        db_session.add(log)
        logs.append(log)
    await db_session.commit()
    for log in logs:
        await db_session.refresh(log)
    return logs


# ============================================================
# List
# ============================================================


async def test_list_emails_empty(client, admin_token):
    """空库时返回空列表。"""
    resp = await client.get(
        "/api/notification/v1/emails", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0}


async def test_list_emails_pagination(client, admin_token, db_session):
    """分页参数正确。"""
    await _seed(db_session, 5)
    resp = await client.get(
        "/api/notification/v1/emails?page=1&page_size=2",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 5
    assert len(data["items"]) == 2


async def test_list_emails_filter_status(client, admin_token, db_session):
    """status 过滤。"""
    await _seed(db_session, 2, status="sent")
    await _seed(db_session, 3, status="failed")
    resp = await client.get(
        "/api/notification/v1/emails?status=failed",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert all(item["status"] == "failed" for item in data["items"])


async def test_list_emails_order_desc(client, admin_token, db_session):
    """列表按 id 倒序。"""
    await _seed(db_session, 3)
    resp = await client.get(
        "/api/notification/v1/emails", headers=_auth(admin_token)
    )
    data = resp.json()
    ids = [item["id"] for item in data["items"]]
    assert ids == sorted(ids, reverse=True)


async def test_list_requires_auth(client):
    """未认证返回 401。"""
    resp = await client.get("/api/notification/v1/emails")
    assert resp.status_code == 401


# ============================================================
# Detail
# ============================================================


async def test_get_email_detail(client, admin_token, db_session):
    """获取详情。"""
    logs = await _seed(db_session, 1)
    log_id = logs[0].id
    resp = await client.get(
        f"/api/notification/v1/emails/{log_id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == log_id
    assert data["subject"] == "subj-0"
    assert data["to_recipients"] == ["user0@example.com"]


async def test_get_email_not_found(client, admin_token):
    """不存在的日志返回 404。"""
    resp = await client.get(
        "/api/notification/v1/emails/99999", headers=_auth(admin_token)
    )
    assert resp.status_code == 404
