"""KVStore Keys API 端到端测试。

覆盖 Keys API 的完整 CRUD + 搜索 + 分页 + 缓存 + 配额 + 导入/导出。
使用 ASGITransport 直接测试 FastAPI 应用，db_session 创建测试数据，
cache fixture 管理 Redis（同时赋值到 app.state.cache）。
"""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.modules.kvstore.models import Space
from app.modules.kvstore.services import get_kv_cached
from app.modules.user.models import User
from basic_tool.crypto.password import hash_password


async def _create_user(
    db_session,
    username="admin",
    role="admin",
) -> User:
    """创建用户并返回（密码 = 用户名）。

    Args:
        db_session: 数据库会话。
        username: 用户名（同时作为密码）。
        role: 角色（admin/user）。

    Returns:
        创建好的 User 对象。
    """
    user = User(
        username=username,
        password_hash=hash_password(username),
        role=role,
        status="active",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _create_space(
    db_session,
    user_id,
    name="test-space",
    visibility="private",
) -> Space:
    """创建 Space 并返回。

    Args:
        db_session: 数据库会话。
        user_id: 所有者用户 ID。
        name: Space 名称。
        visibility: 可见性（private/public）。

    Returns:
        创建好的 Space 对象。
    """
    space = Space(user_id=user_id, name=name, visibility=visibility)
    db_session.add(space)
    await db_session.commit()
    await db_session.refresh(space)
    return space


async def _login(client: AsyncClient, username: str) -> str:
    """登录并返回 access_token。

    Args:
        client: HTTP 测试客户端。
        username: 用户名（密码 = 用户名）。

    Returns:
        JWT access_token。
    """
    resp = await client.post(
        "/token",
        data={"username": username, "password": username},
    )
    return resp.json()["access_token"]


@pytest.fixture
async def env(db_session, cache):
    """创建测试环境：admin 用户 + private space + token + client。

    设置 app.state.cache（ASGITransport 不触发 lifespan）。

    Yields:
        (client, token, space_id, admin_user, db_session, cache)
    """
    admin = await _create_user(db_session)
    space = await _create_space(db_session, admin.id)
    app.state.cache = cache

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        token = await _login(ac, "admin")
        yield ac, token, space.id, admin, db_session, cache


def _auth(token: str) -> dict:
    """构造 Authorization 请求头。"""
    return {"Authorization": f"Bearer {token}"}


# === CRUD 测试 ===


async def test_create_key(env):
    """POST 创建 KV 条目 → 201 + 返回创建的条目。"""
    client, token, space_id, *_ = env
    resp = await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "foo", "value": "bar"},
        headers=_auth(token),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["key"] == "foo"
    assert body["value"] == "bar"
    assert body["value_type"] == "string"


async def test_get_key_cache_miss_then_hit(env):
    """GET 单个 KV：第一次缓存未命中（回填），第二次命中。"""
    client, token, space_id, _, _, cache = env

    await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "ck", "value": "v1"},
        headers=_auth(token),
    )
    resp1 = await client.get(
        f"/api/kvstore/v1/spaces/{space_id}/keys/ck",
        headers=_auth(token),
    )
    assert resp1.status_code == 200
    assert resp1.json()["value"] == "v1"

    cached = await get_kv_cached(cache, space_id, "ck")
    assert cached is not None
    assert cached["key"] == "ck"

    resp2 = await client.get(
        f"/api/kvstore/v1/spaces/{space_id}/keys/ck",
        headers=_auth(token),
    )
    assert resp2.status_code == 200
    assert resp2.json()["value"] == "v1"


async def test_list_keys_search(env):
    """GET 列表 + 搜索：创建 apple/app-1/banana，搜 "app" → apple + app-1。"""
    client, token, space_id, *_ = env
    for k in ["apple", "app-1", "banana"]:
        await client.post(
            f"/api/kvstore/v1/spaces/{space_id}/keys",
            json={"key": k, "value": "x"},
            headers=_auth(token),
        )
    resp = await client.get(
        f"/api/kvstore/v1/spaces/{space_id}/keys?search=app",
        headers=_auth(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    keys = [item["key"] for item in body]
    assert sorted(keys) == ["app-1", "apple"]


async def test_list_keys_returns_all(env):
    """GET 列表全量返回（不分页）：创建 5 个 key → 返回 5 个。"""
    client, token, space_id, *_ = env
    for i in range(5):
        await client.post(
            f"/api/kvstore/v1/spaces/{space_id}/keys",
            json={"key": f"k{i}", "value": "x"},
            headers=_auth(token),
        )
    resp = await client.get(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        headers=_auth(token),
    )
    assert resp.status_code == 200
    assert len(resp.json()) == 5


async def test_update_key(env):
    """PUT 更新 KV → 200 + 返回新值。"""
    client, token, space_id, *_ = env
    await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "u", "value": "old"},
        headers=_auth(token),
    )
    resp = await client.put(
        f"/api/kvstore/v1/spaces/{space_id}/keys/u",
        json={"value": "new", "value_type": "string"},
        headers=_auth(token),
    )
    assert resp.status_code == 200
    assert resp.json()["value"] == "new"


async def test_delete_key(env):
    """DELETE 删除 KV → 204，再次 GET → 404。"""
    client, token, space_id, *_ = env
    await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "del", "value": "x"},
        headers=_auth(token),
    )
    resp = await client.delete(
        f"/api/kvstore/v1/spaces/{space_id}/keys/del",
        headers=_auth(token),
    )
    assert resp.status_code == 204
    resp2 = await client.get(
        f"/api/kvstore/v1/spaces/{space_id}/keys/del",
        headers=_auth(token),
    )
    assert resp2.status_code == 404


# === 配额测试 ===


async def test_quota_exceeded(env):
    """配额超限：单个 space 最多 50 个 KV，第 51 个返回 429。"""
    client, _, _, _, db_session, _ = env

    user = await _create_user(db_session, username="quotauser", role="user")
    space = await _create_space(db_session, user.id, name="quota-space")
    token = await _login(client, "quotauser")

    base = f"/api/kvstore/v1/spaces/{space.id}/keys"
    # 创建 50 个 key（上限）
    for i in range(50):
        r = await client.post(
            base, json={"key": f"k{i}", "value": "1"}, headers=_auth(token)
        )
        assert r.status_code == 201, f"k{i} should succeed: {r.text}"
    # 第 51 个应该被拒绝
    r51 = await client.post(
        base, json={"key": "k50", "value": "1"}, headers=_auth(token)
    )
    assert r51.status_code == 429


# === 导入/导出测试 ===


async def test_import_overwrite(env):
    """批量导入（overwrite 策略）：已存在覆盖，新 key 创建。"""
    client, token, space_id, *_ = env
    await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "a", "value": "old"},
        headers=_auth(token),
    )
    resp = await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys/import",
        json={
            "strategy": "overwrite",
            "keys": [
                {"key": "a", "value": "new"},
                {"key": "b", "value": "fresh"},
            ],
        },
        headers=_auth(token),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["imported"] == 1
    assert body["overwritten"] == 1
    assert body["skipped"] == 0

    get_a = await client.get(
        f"/api/kvstore/v1/spaces/{space_id}/keys/a", headers=_auth(token)
    )
    assert get_a.json()["value"] == "new"


async def test_import_skip(env):
    """批量导入（skip 策略）：已存在跳过，新 key 创建。"""
    client, token, space_id, *_ = env
    await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "a", "value": "keep"},
        headers=_auth(token),
    )
    resp = await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys/import",
        json={
            "strategy": "skip",
            "keys": [
                {"key": "a", "value": "changed"},
                {"key": "b", "value": "new"},
            ],
        },
        headers=_auth(token),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["imported"] == 1
    assert body["skipped"] == 1
    assert body["overwritten"] == 0

    get_a = await client.get(
        f"/api/kvstore/v1/spaces/{space_id}/keys/a", headers=_auth(token)
    )
    assert get_a.json()["value"] == "keep"


async def test_export(env):
    """导出 Space 所有 KV → 返回全部条目。"""
    client, token, space_id, *_ = env
    for k in ["x", "y", "z"]:
        await client.post(
            f"/api/kvstore/v1/spaces/{space_id}/keys",
            json={"key": k, "value": k + "_v"},
            headers=_auth(token),
        )
    resp = await client.get(
        f"/api/kvstore/v1/spaces/{space_id}/keys/export",
        headers=_auth(token),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 3
    keys = [item["key"] for item in body]
    assert sorted(keys) == ["x", "y", "z"]


# === JSON 校验测试 ===


async def test_json_validation_invalid(env):
    """创建 value_type=json 但 value 非法 JSON → 400。"""
    client, token, space_id, *_ = env
    resp = await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "bad", "value": "{not json", "value_type": "json"},
        headers=_auth(token),
    )
    assert resp.status_code == 400


async def test_json_validation_valid(env):
    """创建 value_type=json 且 value 合法 JSON → 201。"""
    client, token, space_id, *_ = env
    resp = await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "good", "value": '{"a": 1}', "value_type": "json"},
        headers=_auth(token),
    )
    assert resp.status_code == 201
    assert resp.json()["value_type"] == "json"


# === 权限测试 ===


async def test_write_forbidden_for_non_owner(env):
    """非 owner 写他人私有 Space → 403。"""
    client, _, space_id, admin, db_session, _ = env

    user2 = await _create_user(db_session, username="user2", role="user")
    token2 = await _login(client, "user2")

    resp = await client.post(
        f"/api/kvstore/v1/spaces/{space_id}/keys",
        json={"key": "hack", "value": "x"},
        headers=_auth(token2),
    )
    assert resp.status_code == 403


# ====== 补充：description / 重复 key / 404 / 非法 JSON ======


async def test_create_key_with_description(client, admin_token, db_session):
    """创建 KV 时带 description。"""
    space_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "desc-test"},
        headers=_auth(admin_token),
    )
    sid = space_resp.json()["id"]

    resp = await client.post(
        f"/api/kvstore/v1/spaces/{sid}/keys",
        json={"key": "k1", "value": "v1", "description": "this is a test key"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    assert resp.json()["description"] == "this is a test key"


async def test_update_key_description(client, admin_token, db_session):
    """更新 KV 的 description。"""
    space_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "desc-update-test"},
        headers=_auth(admin_token),
    )
    sid = space_resp.json()["id"]
    await client.post(
        f"/api/kvstore/v1/spaces/{sid}/keys",
        json={"key": "k1", "value": "v1"},
        headers=_auth(admin_token),
    )
    resp = await client.put(
        f"/api/kvstore/v1/spaces/{sid}/keys/k1",
        json={"value": "v2", "description": "updated desc"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["description"] == "updated desc"


async def test_create_duplicate_key(client, admin_token):
    """POST /keys — 重复 key 返回 409。"""
    space_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "dup-key-test"},
        headers=_auth(admin_token),
    )
    sid = space_resp.json()["id"]

    first = await client.post(
        f"/api/kvstore/v1/spaces/{sid}/keys",
        json={"key": "dup", "value": "v"},
        headers=_auth(admin_token),
    )
    assert first.status_code == 201

    second = await client.post(
        f"/api/kvstore/v1/spaces/{sid}/keys",
        json={"key": "dup", "value": "v"},
        headers=_auth(admin_token),
    )
    assert second.status_code == 409


async def test_update_key_not_found(client, admin_token):
    """PUT /keys/{nonexistent} — 404。"""
    space_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "404-update-test"},
        headers=_auth(admin_token),
    )
    sid = space_resp.json()["id"]

    resp = await client.put(
        f"/api/kvstore/v1/spaces/{sid}/keys/nonexistent",
        json={"value": "v"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 404


async def test_delete_key_not_found(client, admin_token):
    """DELETE /keys/{nonexistent} — 404。"""
    space_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "404-delete-test"},
        headers=_auth(admin_token),
    )
    sid = space_resp.json()["id"]

    resp = await client.delete(
        f"/api/kvstore/v1/spaces/{sid}/keys/nonexistent",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 404


async def test_update_key_invalid_json(client, admin_token):
    """PUT /keys — value_type=json 但 value 非法返回 400。"""
    space_resp = await client.post(
        "/api/kvstore/v1/spaces",
        json={"name": "json-update-test"},
        headers=_auth(admin_token),
    )
    sid = space_resp.json()["id"]
    await client.post(
        f"/api/kvstore/v1/spaces/{sid}/keys",
        json={"key": "jk", "value": "{}"},
        headers=_auth(admin_token),
    )
    resp = await client.put(
        f"/api/kvstore/v1/spaces/{sid}/keys/jk",
        json={"value": "{invalid", "value_type": "json"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400
