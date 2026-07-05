"""邮件日志删除权限测试。"""

import json

import pytest

from app.modules.notification.models import EmailLog

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _seed_one(db_session) -> EmailLog:
    log = EmailLog(
        to_recipients=json.dumps(["x@example.com"]),
        subject="s",
        body="b",
        status="sent",
        sent_by=1,
    )
    db_session.add(log)
    await db_session.commit()
    await db_session.refresh(log)
    return log


async def test_admin_can_delete(client, admin_token, db_session):
    """admin 可以删除日志。"""
    log = await _seed_one(db_session)
    resp = await client.delete(
        f"/api/notification/v1/emails/{log.id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 204

    resp2 = await client.get(
        f"/api/notification/v1/emails/{log.id}", headers=_auth(admin_token)
    )
    assert resp2.status_code == 404


async def test_normal_user_cannot_delete(client, user_token, db_session):
    """普通用户删除返回 403。"""
    log = await _seed_one(db_session)
    resp = await client.delete(
        f"/api/notification/v1/emails/{log.id}", headers=_auth(user_token)
    )
    assert resp.status_code == 403


async def test_delete_not_found(client, admin_token):
    """删除不存在的日志返回 404。"""
    resp = await client.delete(
        "/api/notification/v1/emails/99999", headers=_auth(admin_token)
    )
    assert resp.status_code == 404


async def test_delete_requires_auth(client, db_session):
    """未认证返回 401。"""
    log = await _seed_one(db_session)
    resp = await client.delete(f"/api/notification/v1/emails/{log.id}")
    assert resp.status_code == 401
