"""认证端点测试。

测试 POST /token 登录端点及 JWT 用户加载器的各种场景：
- 正确账密 → 200 + access_token
- 错误密码 → 401
- 不存在的用户 → 401
- 禁用用户登录 → 401
- 禁用用户的有效 JWT 被拒 → 401
"""

import pytest

from app.modules.user.models import User
from basic_tool.crypto.password import hash_password


async def test_login_success(client, admin_user):
    """POST /token 正确账密应返回 200 和 access_token。"""
    resp = await client.post(
        "/token",
        data={"username": "admin_test", "password": "admin123"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"


async def test_login_wrong_password(client, admin_user):
    """POST /token 密码错误应返回 401。"""
    resp = await client.post(
        "/token",
        data={"username": "admin_test", "password": "wrongpassword"},
    )
    assert resp.status_code == 401


async def test_login_nonexistent_user(client, admin_user):
    """POST /token 不存在的用户应返回 401。"""
    resp = await client.post(
        "/token",
        data={"username": "nobody", "password": "whatever"},
    )
    assert resp.status_code == 401


async def test_login_disabled_user(client, disabled_user):
    """POST /token 被禁用用户登录应返回 401。"""
    resp = await client.post(
        "/token",
        data={"username": "disabled_test", "password": "disabled123"},
    )
    assert resp.status_code == 401


async def test_user_loader_rejects_disabled(client, db_session):
    """禁用用户的有效 JWT 访问受保护端点应返回 401。

    流程：创建 active 用户 → 登录拿 token → 禁用该用户 →
    用旧 token 访问 /me → user_loader 返回 None → 401。
    """
    user = User(
        username="temp_active",
        password_hash=hash_password("temp123"),
        role="user",
        status="active",
    )
    db_session.add(user)
    await db_session.commit()

    resp = await client.post(
        "/token",
        data={"username": "temp_active", "password": "temp123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]

    user.status = "disabled"
    await db_session.commit()

    resp2 = await client.get(
        "/api/system/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp2.status_code == 401
