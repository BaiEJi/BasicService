"""端到端集成测试。

验证完整的用户流程：
    admin 登录 → 创建普通用户 → 普通用户登录 → 创建 Space →
    创建 KV → 搜索 KV → 导入 KV → 导出 KV → 删除 Space → 验证级联删除

覆盖跨模块（auth + system/users + kvstore/spaces + kvstore/keys）的
完整业务路径，确保三个 router 在 main.py 中正确注册、RBAC 与
应用层级联删除协同工作。

注意：
    - ASGITransport 不触发 lifespan，因此 admin 用户需通过 db_session
      手动创建，app.state.cache 也需手动赋值。
    - db_session（NullPool）与 app 的 get_db() 共享同一数据库，
      所以 API 写入的数据对 db_session 可见，反之亦然。
"""

import pytest
from sqlalchemy import select

from app.main import app
from app.modules.kvstore.models import KvEntry, Space
from app.modules.user.models import User
from basic_tool.crypto.password import hash_password


@pytest.mark.asyncio
class TestEndToEnd:
    """端到端流程测试套件。"""

    async def test_full_flow(self, client, db_session, cache):
        """完整端到端流程：登录 → CRUD → 搜索 → 导入导出 → 级联删除。

        步骤：
            1. 手动创建 admin 用户（ASGITransport 不触发 lifespan）。
            2. admin 登录获取 JWT。
            3. admin 创建普通用户 tester。
            4. tester 登录获取 JWT。
            5. tester 创建 private Space。
            6. tester 创建 KV (hello=world)。
            7. tester 获取该 KV，验证值。
            8. tester 搜索 KV（search=hel），验证 total。
            9. tester 批量导入 2 个 KV（overwrite 策略）。
            10. tester 导出全部 KV，验证包含 hello/imported1。
            11. tester 删除 Space（应用层级联删除 KV + 清理缓存）。
            12. 通过 db_session 验证 KvEntry 与 Space 均被删除。

        Args:
            client: httpx.AsyncClient（ASGITransport）测试客户端。
            db_session: 直连数据库的异步会话（NullPool）。
            cache: 初始化好的 Cache 实例。
        """
        app.state.cache = cache

        db_session.add(
            User(
                username="admin",
                password_hash=hash_password("admin"),
                role="admin",
                status="active",
            )
        )
        await db_session.commit()

        resp = await client.post(
            "/token", data={"username": "admin", "password": "admin"}
        )
        assert resp.status_code == 200
        admin_token = resp.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        resp = await client.post(
            "/api/system/v1/users",
            json={"username": "tester", "password": "test123"},
            headers=admin_headers,
        )
        assert resp.status_code == 201

        resp = await client.post(
            "/token", data={"username": "tester", "password": "test123"}
        )
        assert resp.status_code == 200
        tester_token = resp.json()["access_token"]
        tester_headers = {"Authorization": f"Bearer {tester_token}"}

        resp = await client.post(
            "/api/kvstore/v1/spaces",
            json={"name": "e2e_space", "visibility": "private"},
            headers=tester_headers,
        )
        assert resp.status_code == 201
        space_id = resp.json()["id"]

        resp = await client.post(
            f"/api/kvstore/v1/spaces/{space_id}/keys",
            json={"key": "hello", "value": "world", "value_type": "string"},
            headers=tester_headers,
        )
        assert resp.status_code == 201

        resp = await client.get(
            f"/api/kvstore/v1/spaces/{space_id}/keys/hello",
            headers=tester_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["value"] == "world"

        resp = await client.get(
            f"/api/kvstore/v1/spaces/{space_id}/keys?search=hel",
            headers=tester_headers,
        )
        assert resp.status_code == 200
        assert len(resp.json()) == 1

        resp = await client.post(
            f"/api/kvstore/v1/spaces/{space_id}/keys/import",
            json={
                "keys": [
                    {"key": "imported1", "value": "val1"},
                    {"key": "imported2", "value": "val2"},
                ],
                "strategy": "overwrite",
            },
            headers=tester_headers,
        )
        assert resp.status_code == 201
        assert resp.json()["imported"] == 2

        resp = await client.get(
            f"/api/kvstore/v1/spaces/{space_id}/keys/export",
            headers=tester_headers,
        )
        assert resp.status_code == 200
        exported_keys = {item["key"] for item in resp.json()}
        assert "hello" in exported_keys
        assert "imported1" in exported_keys

        resp = await client.delete(
            f"/api/kvstore/v1/spaces/{space_id}",
            headers=tester_headers,
        )
        assert resp.status_code == 204

        kv_result = await db_session.execute(
            select(KvEntry).where(KvEntry.space_id == space_id)
        )
        assert kv_result.scalars().all() == []

        space_check = await db_session.execute(
            select(Space).where(Space.id == space_id)
        )
        assert space_check.scalar_one_or_none() is None

    async def test_admin_can_manage_all_users(self, client, db_session):
        """admin 可以列出所有用户。

        Args:
            client: httpx.AsyncClient（ASGITransport）测试客户端。
            db_session: 直连数据库的异步会话（NullPool）。
        """
        db_session.add(
            User(
                username="admin",
                password_hash=hash_password("admin"),
                role="admin",
                status="active",
            )
        )
        await db_session.commit()

        resp = await client.post(
            "/token", data={"username": "admin", "password": "admin"}
        )
        admin_token = resp.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        resp = await client.get("/api/system/v1/users", headers=admin_headers)
        assert resp.status_code == 200
        assert len(resp.json()) >= 1

    async def test_cors_and_route_prefixes(self, client, db_session):
        """验证路由前缀正确注册。

        覆盖三个 router 的关键路径：
            - /health（SDK 自动注册）
            - /api/system/v1/users/me（system router）
            - /api/kvstore/v1/spaces（kvstore-spaces router）

        Args:
            client: httpx.AsyncClient（ASGITransport）测试客户端。
            db_session: 直连数据库的异步会话（NullPool）。
        """
        db_session.add(
            User(
                username="admin",
                password_hash=hash_password("admin"),
                role="admin",
                status="active",
            )
        )
        await db_session.commit()

        resp = await client.post(
            "/token", data={"username": "admin", "password": "admin"}
        )
        token = resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        resp = await client.get("/api/system/v1/users/me", headers=headers)
        assert resp.status_code == 200

        resp = await client.get("/api/kvstore/v1/spaces", headers=headers)
        assert resp.status_code == 200

        resp = await client.get("/health")
        assert resp.status_code == 200
