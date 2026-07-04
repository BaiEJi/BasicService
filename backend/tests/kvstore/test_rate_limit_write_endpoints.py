"""KV 写端点限流集成测试（per-space，所有用户共享）。

验证：
- 对同一个 space 的写操作（无论来自哪个用户/admin）共享 space.rate_limit 配额
"""

import pytest

from app.modules.user.models import User
from basic_tool.crypto.password import hash_password


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _create_admin_and_login(client, db_session, username):
    """创建管理员用户并登录（admin 可写任何 space）。"""
    user = User(
        username=username,
        password_hash=hash_password("pw"),
        role="admin",
        status="active",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    login = await client.post("/token", data={"username": username, "password": "pw"})
    assert login.status_code == 200
    return _auth(login.json()["access_token"])


async def test_rate_limit_shared_across_users(client, admin_token, db_session):
    """两个 admin 对同一个 space 写，共享 space.rate_limit 配额。

    space.rate_limit=3：admin A 写 2 个，admin B 写 1 个 → 第 4 次 429。
    证明限流以 space 为维度，而非 per-user。
    """
    space_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "shared-limit", "rate_limit": 3},
        headers=_auth(admin_token),
    )
    space_id = space_resp.json()["id"]

    # admin A 写 2 个
    headers_a = await _create_admin_and_login(client, db_session, "adminA")
    for i in range(2):
        r = await client.post(
            f"/api/kvstore/v1/spaces/{space_id}/keys",
            json={"key": f"a-{i}", "value": "v"},
            headers=headers_a,
        )
        assert r.status_code == 201, r.text

    # admin B 写 1 个（共享计数器，这是第 3 次）
    headers_b = await _create_admin_and_login(client, db_session, "adminB")
    r = await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "b-0", "value": "v"},
        headers=headers_b,
    )
    assert r.status_code == 201, r.text

    # 第 4 次（无论谁）应 429
    r4 = await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "overflow", "value": "v"},
        headers=headers_a,
    )
    assert r4.status_code == 429, r4.text
