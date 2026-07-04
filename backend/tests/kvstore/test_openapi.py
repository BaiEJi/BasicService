"""OpenAPI token 鉴权端点测试。

覆盖 /api/openapi/v1/ 下的三个端点：
- GET  /spaces/{space_id}/keys        — 全量列表
- GET  /spaces/{space_id}/keys/{key}   — 单条获取（cache-aside）
- POST /spaces/{space_id}/keys         — 创建 KV

鉴权方式：X-API-Token 请求头。
权限/限流/配额与 JWT 路径一致。
"""

import pytest
from sqlalchemy import select

from app.modules.user.models import User
from app.modules.kvstore.models import KvEntry, Space
from basic_tool.crypto.password import hash_password


async def _setup_user_and_space(client, db_session):
    """创建普通用户 + space + 登录信息，返回 (token_headers, space_id, admin_headers)。"""
    # 用户
    user = User(username="apiuser", password_hash=hash_password("pw"), role="user", status="active")
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # admin 创建 space 给这个用户
    admin = User(username="apiadmin", password_hash=hash_password("pw"), role="admin", status="active")
    db_session.add(admin)
    await db_session.commit()
    await db_session.refresh(admin)

    admin_login = await client.post("/token", data={"username": "apiadmin", "password": "pw"})
    admin_token = admin_login.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # admin 创建 private space，owner=user
    space = Space(user_id=user.id, name="api-test-space", visibility="private", rate_limit=100)
    db_session.add(space)
    await db_session.commit()
    await db_session.refresh(space)

    token_headers = {"X-API-Token": user.api_token}
    return token_headers, space.id, admin_headers, user


async def test_op_list_keys_success(client, db_session):
    """GET openapi keys — token 鉴权获取 space 全部 KV。"""
    token_headers, space_id, _, _ = await _setup_user_and_space(client, db_session)

    # 通过 JWT 路径建几条 KV
    resp = await client.get(
        f"/api/openapi/v1/spaces/{space_id}/keys",
        headers=token_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json() == []

    # 建 3 条
    for k in ["a", "b", "c"]:
        db_session.add(KvEntry(space_id=space_id, key=k, value=f"v-{k}"))
    await db_session.commit()

    resp2 = await client.get(
        f"/api/openapi/v1/spaces/{space_id}/keys",
        headers=token_headers,
    )
    assert resp2.status_code == 200
    keys = [item["key"] for item in resp2.json()]
    assert keys == ["a", "b", "c"]


async def test_op_list_keys_search(client, db_session):
    """GET openapi keys + search — 按关键词过滤。"""
    token_headers, space_id, _, _ = await _setup_user_and_space(client, db_session)
    for k in ["apple", "banana", "apricot"]:
        db_session.add(KvEntry(space_id=space_id, key=k, value="v"))
    await db_session.commit()

    resp = await client.get(
        f"/api/openapi/v1/spaces/{space_id}/keys?search=ap",
        headers=token_headers,
    )
    assert resp.status_code == 200
    keys = [item["key"] for item in resp.json()]
    assert sorted(keys) == ["apple", "apricot"]


async def test_op_get_key_success(client, db_session):
    """GET openapi keys/{key} — 获取单条 KV。"""
    token_headers, space_id, _, _ = await _setup_user_and_space(client, db_session)
    db_session.add(KvEntry(space_id=space_id, key="mykey", value="myval", value_type="string"))
    await db_session.commit()

    resp = await client.get(
        f"/api/openapi/v1/spaces/{space_id}/keys/mykey",
        headers=token_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["key"] == "mykey"
    assert resp.json()["value"] == "myval"


async def test_op_get_key_not_found(client, db_session):
    """GET openapi keys/{nonexistent} — 404。"""
    token_headers, space_id, _, _ = await _setup_user_and_space(client, db_session)
    resp = await client.get(
        f"/api/openapi/v1/spaces/{space_id}/keys/nonexistent",
        headers=token_headers,
    )
    assert resp.status_code == 404


async def test_op_create_key_success(client, db_session):
    """POST openapi keys — token 鉴权创建 KV。"""
    token_headers, space_id, _, _ = await _setup_user_and_space(client, db_session)
    resp = await client.post(
        f"/api/openapi/v1/spaces/{space_id}/keys",
        json={"key": "created", "value": "via-openapi", "description": "test"},
        headers=token_headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["key"] == "created"
    assert resp.json()["value"] == "via-openapi"
    assert resp.json()["description"] == "test"


async def test_op_create_key_duplicate(client, db_session):
    """POST openapi keys — 重复 key 409。"""
    token_headers, space_id, _, _ = await _setup_user_and_space(client, db_session)
    await client.post(
        f"/api/openapi/v1/spaces/{space_id}/keys",
        json={"key": "dup", "value": "v1"},
        headers=token_headers,
    )
    resp = await client.post(
        f"/api/openapi/v1/spaces/{space_id}/keys",
        json={"key": "dup", "value": "v2"},
        headers=token_headers,
    )
    assert resp.status_code == 409


async def test_op_no_token(client, db_session):
    """缺少 X-API-Token 头 → 401。"""
    _, space_id, _, _ = await _setup_user_and_space(client, db_session)
    resp = await client.get(f"/api/openapi/v1/spaces/{space_id}/keys")
    assert resp.status_code == 401


async def test_op_invalid_token(client, db_session):
    """无效 token → 401。"""
    _, space_id, _, _ = await _setup_user_and_space(client, db_session)
    resp = await client.get(
        f"/api/openapi/v1/spaces/{space_id}/keys",
        headers={"X-API-Token": "invalid-token-value"},
    )
    assert resp.status_code == 401


async def test_op_private_space_forbidden(client, db_session):
    """无权访问的 private space → 403。"""
    # 用户 A 的 private space
    user_a = User(username="userA", password_hash=hash_password("pw"), role="user", status="active")
    db_session.add(user_a)
    await db_session.commit()
    await db_session.refresh(user_a)

    space = Space(user_id=user_a.id, name="private-a", visibility="private", rate_limit=100)
    db_session.add(space)
    await db_session.commit()
    await db_session.refresh(space)

    # 用户 B 的 token 尝试访问
    user_b = User(username="userB", password_hash=hash_password("pw"), role="user", status="active")
    db_session.add(user_b)
    await db_session.commit()
    await db_session.refresh(user_b)

    resp = await client.get(
        f"/api/openapi/v1/spaces/{space.id}/keys",
        headers={"X-API-Token": user_b.api_token},
    )
    assert resp.status_code == 403


async def test_op_public_space_readable(client, db_session):
    """public space 任何人通过 token 可读。"""
    user_a = User(username="pubowner", password_hash=hash_password("pw"), role="user", status="active")
    db_session.add(user_a)
    await db_session.commit()
    await db_session.refresh(user_a)

    space = Space(user_id=user_a.id, name="pub-space", visibility="public", rate_limit=100)
    db_session.add(space)
    await db_session.commit()
    await db_session.refresh(space)

    db_session.add(KvEntry(space_id=space.id, key="shared", value="data"))
    await db_session.commit()

    # 另一个用户
    user_b = User(username="pubreader", password_hash=hash_password("pw"), role="user", status="active")
    db_session.add(user_b)
    await db_session.commit()
    await db_session.refresh(user_b)

    resp = await client.get(
        f"/api/openapi/v1/spaces/{space.id}/keys",
        headers={"X-API-Token": user_b.api_token},
    )
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["key"] == "shared"


async def test_op_create_key_forbidden_for_public_reader(client, db_session):
    """非 owner 对 public space 写 → 403。"""
    user_a = User(username="owner2", password_hash=hash_password("pw"), role="user", status="active")
    db_session.add(user_a)
    await db_session.commit()
    await db_session.refresh(user_a)

    space = Space(user_id=user_a.id, name="pub-write-test", visibility="public", rate_limit=100)
    db_session.add(space)
    await db_session.commit()
    await db_session.refresh(space)

    user_b = User(username="reader2", password_hash=hash_password("pw"), role="user", status="active")
    db_session.add(user_b)
    await db_session.commit()
    await db_session.refresh(user_b)

    resp = await client.post(
        f"/api/openapi/v1/spaces/{space.id}/keys",
        json={"key": "hack", "value": "x"},
        headers={"X-API-Token": user_b.api_token},
    )
    assert resp.status_code == 403


async def test_op_space_not_found(client, db_session):
    """不存在的 space → 404。"""
    token_headers, _, _, _ = await _setup_user_and_space(client, db_session)
    resp = await client.get(
        "/api/openapi/v1/spaces/99999/keys",
        headers=token_headers,
    )
    assert resp.status_code == 404
