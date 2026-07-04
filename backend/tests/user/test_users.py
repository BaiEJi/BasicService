"""System Users API 端点测试。

覆盖 /api/system/v1/users 下的全部端点：
- GET    /me                 — 当前用户信息（任意已登录用户）
- GET    ""                  — 用户列表（仅 admin）
- POST   ""                  — 创建用户（仅 admin）
- PUT    /{user_id}          — 更新用户（仅 admin，含 status 禁用/启用）
- DELETE /{user_id}          — 删除用户（仅 admin，级联删 space+KV+缓存）

测试隔离：
- db_session fixture 每个用例前后 create_all/drop_all，表结构干净。
- cache fixture 每个用例前后清理 kv:* / rate:* key。
- ASGITransport 不触发 lifespan，故 ensure_admin 不会自动执行；
  共享 fixtures（admin_user / normal_user / admin_token / user_token）
  在 conftest.py 中统一管理。
"""

import pytest
from sqlalchemy import select

from app.main import app
from app.modules.kvstore.models import KvEntry, Space
from app.modules.user.models import User
from basic_tool.crypto.password import hash_password


def _auth(token: str) -> dict:
    """构造 Authorization 请求头。"""
    return {"Authorization": f"Bearer {token}"}


# === GET /me ===


async def test_get_me(client, admin_token):
    """GET /me — 获取自身信息，返回 200 且用户名正确。"""
    resp = await client.get("/api/system/v1/users/me", headers=_auth(admin_token))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["username"] == "admin_test"
    assert body["role"] == "admin"


async def test_get_me_without_token(client):
    """GET /me 无 token — 401。"""
    resp = await client.get("/api/system/v1/users/me")
    assert resp.status_code == 401, resp.text


async def test_user_response_no_password_hash(client, admin_token):
    """GET /me 响应 JSON 中不应包含 password_hash 字段。"""
    resp = await client.get("/api/system/v1/users/me", headers=_auth(admin_token))
    assert resp.status_code == 200, resp.text
    assert "password_hash" not in resp.json()


# === GET "" (list) ===


async def test_list_users_admin(client, admin_token, normal_user):
    """GET "" — admin 列出用户，应包含 admin_test 和 user_test。"""
    resp = await client.get("/api/system/v1/users", headers=_auth(admin_token))
    assert resp.status_code == 200, resp.text
    names = {u["username"] for u in resp.json()}
    assert {"admin_test", "user_test"} <= names


async def test_list_users_normal_forbidden(client, user_token):
    """GET "" — 普通用户请求应返回 403。"""
    resp = await client.get("/api/system/v1/users", headers=_auth(user_token))
    assert resp.status_code == 403, resp.text


# === POST "" (create) ===


async def test_create_user_admin(client, admin_token):
    """POST "" — admin 创建普通用户，返回 201 + 用户信息。"""
    resp = await client.post(
        "/api/system/v1/users",
        json={"username": "newuser", "password": "pass123"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["username"] == "newuser"
    assert body["role"] == "user"
    assert "password_hash" not in body


async def test_create_user_duplicate(client, admin_token):
    """POST "" — 重复用户名应返回 409。"""
    headers = _auth(admin_token)
    payload = {"username": "dup", "password": "p1"}
    first = await client.post("/api/system/v1/users", json=payload, headers=headers)
    assert first.status_code == 201, first.text
    second = await client.post("/api/system/v1/users", json=payload, headers=headers)
    assert second.status_code == 409, second.text


async def test_create_user_normal_forbidden(client, user_token):
    """POST "" — 普通用户请求应返回 403。"""
    resp = await client.post(
        "/api/system/v1/users",
        json={"username": "user3", "password": "p3"},
        headers=_auth(user_token),
    )
    assert resp.status_code == 403, resp.text


# === PUT /{user_id} (update) ===


async def test_update_user_status(client, admin_token, normal_user):
    """PUT /{user_id} — admin 禁用用户后该用户无法登录。"""
    resp = await client.put(
        f"/api/system/v1/users/{normal_user.id}",
        json={"status": "disabled"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "disabled"

    login = await client.post(
        "/token", data={"username": "user_test", "password": "user123"}
    )
    assert login.status_code == 401


async def test_disabled_user_cannot_login(client, admin_token, normal_user):
    """被 admin 禁用后的用户尝试登录应返回 401。"""
    await client.put(
        f"/api/system/v1/users/{normal_user.id}",
        json={"status": "disabled"},
        headers=_auth(admin_token),
    )
    login = await client.post(
        "/token", data={"username": "user_test", "password": "user123"}
    )
    assert login.status_code == 401

    await client.put(
        f"/api/system/v1/users/{normal_user.id}",
        json={"status": "active"},
        headers=_auth(admin_token),
    )
    login2 = await client.post(
        "/token", data={"username": "user_test", "password": "user123"}
    )
    assert login2.status_code == 200


async def test_update_user_admin_updates_others(client, admin_token, normal_user):
    """PUT /{user_id} — admin 更新他人 email，返回 200 且字段已变更。"""
    resp = await client.put(
        f"/api/system/v1/users/{normal_user.id}",
        json={"email": "updated@test.com"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["email"] == "updated@test.com"


# === DELETE /{user_id} ===


async def test_delete_user_cascade(client, db_session, cache, admin_token):
    """DELETE /{user_id} — admin 删除带 space+KV 的用户，应级联删除并清理缓存。

    步骤：
        1. admin 创建普通用户 user2。
        2. 给 user2 建一个 space、space 下建一条 KV，并在 Redis 种一份缓存。
        3. admin 删除 user2 → 204。
        4. 校验 user2、space、KV 均已不存在。
        5. 校验对应 space 的 Redis 缓存已被清理。
    """
    app.state.cache = cache

    create = await client.post(
        "/api/system/v1/users",
        json={"username": "user2", "password": "pass2"},
        headers=_auth(admin_token),
    )
    user2_id = create.json()["id"]

    space = Space(user_id=user2_id, name="s1", visibility="private")
    db_session.add(space)
    await db_session.commit()
    await db_session.refresh(space)
    db_session.add(KvEntry(space_id=space.id, key="k1", value="v1"))
    await db_session.commit()

    from app.modules.kvstore.services import set_kv_cache

    await set_kv_cache(cache, space.id, "k1", {"value": "v1"})
    assert await cache.get_json(f"kv:{space.id}:k1") is not None

    space_id = space.id

    resp = await client.delete(
        f"/api/system/v1/users/{user2_id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 204, resp.text

    users = (
        await db_session.execute(select(User).where(User.id == user2_id))
    ).scalar_one_or_none()
    spaces = (
        await db_session.execute(select(Space).where(Space.id == space_id))
    ).scalar_one_or_none()
    kvs = (
        await db_session.execute(select(KvEntry).where(KvEntry.space_id == space_id))
    ).scalar_one_or_none()
    assert users is None
    assert spaces is None
    assert kvs is None

    assert await cache.get_json(f"kv:{space_id}:k1") is None


async def test_delete_self_forbidden(client, admin_token):
    """DELETE /{user_id} — admin 尝试删除自己应返回 400。"""
    me = await client.get("/api/system/v1/users/me", headers=_auth(admin_token))
    admin_id = me.json()["id"]

    resp = await client.delete(
        f"/api/system/v1/users/{admin_id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 400, resp.text


# ====== 补充：用户详情 / Token / 边界情况 ======


async def test_get_user_detail_admin(client, admin_token, normal_user):
    """GET /users/{user_id} — admin 获取用户详情。"""
    resp = await client.get(
        f"/api/system/v1/users/{normal_user.id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["username"] == "user_test"


async def test_get_user_detail_not_found(client, admin_token):
    """GET /users/{999} — 不存在的用户返回 404。"""
    resp = await client.get(
        "/api/system/v1/users/99999", headers=_auth(admin_token)
    )
    assert resp.status_code == 404, resp.text


async def test_get_user_detail_forbidden_for_normal(client, user_token, admin_user):
    """GET /users/{id} — 普通用户返回 403。"""
    resp = await client.get(
        f"/api/system/v1/users/{admin_user.id}", headers=_auth(user_token)
    )
    assert resp.status_code == 403, resp.text


async def test_regenerate_token_success(client, admin_token, normal_user):
    """POST /users/{id}/regenerate-token — 成功返回新 token。"""
    old_token = normal_user.api_token
    resp = await client.post(
        f"/api/system/v1/users/{normal_user.id}/regenerate-token",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    new_token = resp.json()["api_token"]
    assert new_token != old_token


async def test_regenerate_token_not_found(client, admin_token):
    """POST /users/{999}/regenerate-token — 404。"""
    resp = await client.post(
        "/api/system/v1/users/99999/regenerate-token", headers=_auth(admin_token)
    )
    assert resp.status_code == 404, resp.text


async def test_regenerate_token_forbidden_for_normal(client, user_token, normal_user):
    """POST /users/{id}/regenerate-token — 普通用户 403。"""
    resp = await client.post(
        f"/api/system/v1/users/{normal_user.id}/regenerate-token",
        headers=_auth(user_token),
    )
    assert resp.status_code == 403, resp.text


async def test_admin_cannot_be_disabled(client, admin_token, db_session):
    """PUT /users/{admin_id} — 尝试禁用管理员返回 400。"""
    from app.modules.user.models import User
    admin2 = User(
        username="admin2",
        password_hash=hash_password("p"),
        role="admin",
        status="active",
    )
    db_session.add(admin2)
    await db_session.commit()
    await db_session.refresh(admin2)

    resp = await client.put(
        f"/api/system/v1/users/{admin2.id}",
        json={"status": "disabled"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400, resp.text


async def test_update_user_password(client, admin_token, normal_user):
    """更新密码后可用新密码登录。"""
    await client.put(
        f"/api/system/v1/users/{normal_user.id}",
        json={"password": "newpass"},
        headers=_auth(admin_token),
    )
    login = await client.post(
        "/token", data={"username": "user_test", "password": "newpass"}
    )
    assert login.status_code == 200


async def test_update_user_role(client, admin_token, normal_user):
    """更新角色。"""
    resp = await client.put(
        f"/api/system/v1/users/{normal_user.id}",
        json={"role": "admin"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "admin"


async def test_update_user_email_phone(client, admin_token, normal_user):
    """更新 email 和 phone。"""
    resp = await client.put(
        f"/api/system/v1/users/{normal_user.id}",
        json={"email": "test@test.com", "phone": "13800000000"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["email"] == "test@test.com"
    assert resp.json()["phone"] == "13800000000"


async def test_create_user_with_optional_fields(client, admin_token):
    """创建用户时传入 email/phone。"""
    resp = await client.post(
        "/api/system/v1/users",
        json={
            "username": "fulluser",
            "password": "pass",
            "email": "f@t.com",
            "phone": "123",
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "f@t.com"
    assert body["phone"] == "123"


async def test_update_user_not_found(client, admin_token):
    """PUT /users/{999} — 404。"""
    resp = await client.put(
        "/api/system/v1/users/99999",
        json={"email": "x@y.com"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 404


async def test_delete_user_not_found(client, admin_token):
    """DELETE /users/{999} — 404。"""
    resp = await client.delete(
        "/api/system/v1/users/99999", headers=_auth(admin_token)
    )
    assert resp.status_code == 404
