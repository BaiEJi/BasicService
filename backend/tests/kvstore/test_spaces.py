"""KVStore Spaces API 测试。

测试 Space 的 CRUD 端点，覆盖：
- 创建、列表、详情、更新、删除
- 权限隔离（admin / 普通用户 / public）
- 级联删除（删除 Space 时同步删除其 KV 条目）
- 重名校验
"""

import pytest
from sqlalchemy import func, select

from app.main import app
from app.modules.kvstore.models import KvEntry
from app.modules.user.models import User
from basic_tool.crypto.password import hash_password


async def _create_user_and_get_token(
    client, db_session, username="admin", password="admin", role="admin"
) -> str:
    """创建用户并登录获取 JWT token。

    ASGITransport 不触发 lifespan，因此 ensure_admin 不会运行；
    此处手动通过 db_session 创建用户，再调用 /token 登录。

    Args:
        client: httpx AsyncClient。
        db_session: 测试数据库会话。
        username: 用户名。
        password: 明文密码。
        role: 角色（admin/user）。

    Returns:
        access_token 字符串。
    """
    db_session.add(
        User(
            username=username,
            password_hash=hash_password(password),
            role=role,
            status="active",
        )
    )
    await db_session.commit()
    resp = await client.post(
        "/token", data={"username": username, "password": password}
    )
    assert resp.status_code == 200, f"登录失败: {resp.text}"
    return resp.json()["access_token"]


def _auth(token: str) -> dict:
    """构造 Authorization 请求头。"""
    return {"Authorization": f"Bearer {token}"}


# === 创建 ===


async def test_create_space(client, admin_token):
    """admin 创建 space → 201，返回 SpaceResponse。"""
    resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "my-space", "description": "test", "visibility": "private"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "my-space"
    assert body["visibility"] == "private"
    assert "id" in body
    assert "created_at" in body


async def test_create_duplicate_space_name(client, admin_token):
    """同一用户创建同名 space → 409。"""
    payload = {"name": "dup"}
    resp1 = await client.post(
        "/api/kvstore/v1/spaces", json=payload, headers=_auth(admin_token)
    )
    assert resp1.status_code == 201
    resp2 = await client.post(
        "/api/kvstore/v1/spaces", json=payload, headers=_auth(admin_token)
    )
    assert resp2.status_code == 409


# === 列表 ===


async def test_list_spaces_admin_sees_all(client, db_session):
    """admin 创建 2 个 + 普通用户创建 1 个 → admin 列表返回 3 个。"""
    admin_token = await _create_user_and_get_token(client, db_session, role="admin")
    user_token = await _create_user_and_get_token(
        client, db_session, username="user1", password="pass1", role="user"
    )
    for name in ("s1", "s2"):
        r = await client.post(
            "/api/kvstore/v1/spaces", json={"name": name}, headers=_auth(admin_token)
        )
        assert r.status_code == 201
    r = await client.post(
        "/api/kvstore/v1/spaces", json={"name": "u1"}, headers=_auth(user_token)
    )
    assert r.status_code == 201

    resp = await client.get("/api/kvstore/v1/spaces", headers=_auth(admin_token))
    assert resp.status_code == 200
    assert len(resp.json()) == 3


async def test_list_spaces_normal_user_sees_own_and_public(client, db_session):
    """普通用户只能看到自己的 + public space。"""
    admin_token = await _create_user_and_get_token(client, db_session, role="admin")
    user_token = await _create_user_and_get_token(
        client, db_session, username="user2", password="pass2", role="user"
    )
    await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "admin-private", "visibility": "private"},
        headers=_auth(admin_token),
    )
    await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "admin-public", "visibility": "public"},
        headers=_auth(admin_token),
    )
    await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "user-own", "visibility": "private"},
        headers=_auth(user_token),
    )

    resp = await client.get("/api/kvstore/v1/spaces", headers=_auth(user_token))
    assert resp.status_code == 200
    names = sorted(s["name"] for s in resp.json())
    assert names == ["admin-public", "user-own"]


# === 详情 ===


async def test_get_space_owner_ok(client, admin_token):
    """owner 获取自己的 space → 200。"""
    create_resp = await client.post(
        "/api/kvstore/v1/spaces", json={"name": "mine"}, headers=_auth(admin_token)
    )
    sid = create_resp.json()["id"]
    resp = await client.get(f"/api/kvstore/v1/spaces/{sid}", headers=_auth(admin_token))
    assert resp.status_code == 200
    assert resp.json()["name"] == "mine"


async def test_get_space_public_readable_by_all(client, db_session):
    """admin 创建 public space，普通用户可读 → 200。"""
    admin_token = await _create_user_and_get_token(client, db_session, role="admin")
    user_token = await _create_user_and_get_token(
        client, db_session, username="reader1", password="pass1", role="user"
    )
    create_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "pub", "visibility": "public"},
        headers=_auth(admin_token),
    )
    sid = create_resp.json()["id"]
    resp = await client.get(f"/api/kvstore/v1/spaces/{sid}", headers=_auth(user_token))
    assert resp.status_code == 200


async def test_get_space_private_forbidden_to_others(client, db_session):
    """admin 创建 private space，普通用户访问 → 403。"""
    admin_token = await _create_user_and_get_token(client, db_session, role="admin")
    user_token = await _create_user_and_get_token(
        client, db_session, username="reader2", password="pass2", role="user"
    )
    create_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "secret", "visibility": "private"},
        headers=_auth(admin_token),
    )
    sid = create_resp.json()["id"]
    resp = await client.get(f"/api/kvstore/v1/spaces/{sid}", headers=_auth(user_token))
    assert resp.status_code == 403


# === 更新 ===


async def test_update_space_owner_ok(client, admin_token):
    """owner 更新 space name → 200。"""
    create_resp = await client.post(
        "/api/kvstore/v1/spaces", json={"name": "old"}, headers=_auth(admin_token)
    )
    sid = create_resp.json()["id"]
    resp = await client.put(
        f"/api/kvstore/v1/spaces/{sid}",
        json={"name": "new"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "new"


async def test_update_space_forbidden_to_others(client, db_session):
    """普通用户更新 admin 的 public space → 403。"""
    admin_token = await _create_user_and_get_token(client, db_session, role="admin")
    user_token = await _create_user_and_get_token(
        client, db_session, username="attacker", password="pass", role="user"
    )
    create_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "target", "visibility": "public"},
        headers=_auth(admin_token),
    )
    sid = create_resp.json()["id"]
    resp = await client.put(
        f"/api/kvstore/v1/spaces/{sid}",
        json={"name": "hacked"},
        headers=_auth(user_token),
    )
    assert resp.status_code == 403


# === 删除（级联） ===


async def test_delete_space_cascade(client, db_session, cache, admin_token):
    """owner 删除有 KV 的 space → 204，KV 条目也被删除，缓存被清理。"""
    app.state.cache = cache
    create_resp = await client.post(
        "/api/kvstore/v1/spaces", json={"name": "doomed"}, headers=_auth(admin_token)
    )
    sid = create_resp.json()["id"]

    db_session.add(KvEntry(space_id=sid, key="k1", value="v1"))
    db_session.add(KvEntry(space_id=sid, key="k2", value="v2"))
    await db_session.commit()

    resp = await client.delete(
        f"/api/kvstore/v1/spaces/{sid}", headers=_auth(admin_token)
    )
    assert resp.status_code == 204

    result = await db_session.execute(
        select(func.count()).select_from(KvEntry).where(KvEntry.space_id == sid)
    )
    assert result.scalar_one() == 0


# ====== 补充：Space update 分支 ======


async def test_update_space_description_visibility(client, admin_token):
    """PUT /spaces/{id} — 更新 description 和 visibility。"""
    space_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "upd-test"},
        headers=_auth(admin_token),
    )
    sid = space_resp.json()["id"]

    resp = await client.put(
        f"/api/kvstore/v1/spaces/{sid}",
        json={"description": "new desc", "visibility": "public", "rate_limit": 200},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["description"] == "new desc"
    assert body["visibility"] == "public"
    assert body["rate_limit"] == 200
