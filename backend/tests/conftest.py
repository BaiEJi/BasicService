import re
from collections.abc import AsyncGenerator

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import settings
from app.database import Base, engine, get_db
from app.main import app
from app.modules.kvstore.models import KvEntry, Space  # noqa: F401 — 注册表到 metadata
from app.modules.user.models import User  # noqa: F401 — 注册表到 metadata
from basic_tool.crypto.password import hash_password
from basic_tool.redis.client import Cache

# 测试专用数据库（与生产库隔离，避免 drop_all 销毁生产数据）
_TEST_DATABASE = "basic_services_test"
_TEST_REDIS_DB = 15  # Redis 高位 db，避免与生产 db 0 冲突


def _test_database_url() -> str:
    """将生产 database_url 替换为测试库名。"""
    return re.sub(r"/[^/?]+$", f"/{_TEST_DATABASE}", settings.database_url)


def _test_redis_config():
    """构造测试专用 Redis 配置（使用独立 db，通过 URL 路径段指定）。"""
    test_url = re.sub(r"/\d+$", f"/{_TEST_REDIS_DB}", settings.redis_url)
    cfg = settings.to_redis_config()
    cfg.url = test_url
    return cfg


@pytest.fixture(scope="session", autouse=True)
def _ensure_test_database():
    """确保测试数据库存在（session 级，仅创建一次，同步执行）。"""

    async def _create_if_missing():
        conn = await asyncpg.connect(
            host=settings.pg_host,
            port=settings.pg_port,
            user=settings.pg_user,
            password=settings.pg_password,
            database="postgres",
        )
        try:
            exists = await conn.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = $1", _TEST_DATABASE
            )
            if not exists:
                await conn.execute(f'CREATE DATABASE "{_TEST_DATABASE}"')
                print(f"[conftest] 创建测试数据库: {_TEST_DATABASE}")
        finally:
            await conn.close()

    import asyncio
    asyncio.run(_create_if_missing())
    yield


@pytest.fixture(autouse=True)
async def _dispose_app_engine():
    """每个测试后释放 app 引擎连接池，避免跨事件循环的 asyncpg 错误。

    app.database.engine 是模块级引擎，连接池会绑定到首个使用它的
    事件循环；pytest-asyncio 默认每个测试创建新事件循环。dispose()
    清空连接池后，下一个测试在自己的事件循环上创建新连接。
    """
    yield
    await engine.dispose()


@pytest.fixture(autouse=True)
async def _app_cache(cache: Cache):
    """为每个测试初始化 app.state.cache。

    ASGITransport 不触发 FastAPI lifespan，因此 SDK 的 Cache 不会自动
    init、也不会挂到 app.state。由于写端点的统一限流依赖会读取
    app.state.cache，这里在每条用例前将其赋值并在用例后清理 Redis
    测试 key（rate:* / kv:*）。

    依赖 ``cache`` fixture（已负责 init/close 与 key 清理）。
    """
    app.state.cache = cache
    yield
    # cache fixture 负责 close，这里仅清理引用
    if hasattr(app.state, "cache"):
        del app.state.cache


@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide an async session against a freshly-created schema.

    Uses ``NullPool`` so each connection is created on the current test's
    event loop (avoids asyncpg's loop-bound connection errors across
    pytest-asyncio's per-test loops). Tables are created before and dropped
    after each test for isolation.

    连接独立测试库（basic_services_test），与生产数据完全隔离。
    """
    test_engine = create_async_engine(_test_database_url(), poolclass=NullPool)
    test_session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Override get_db dependency so HTTP requests also use test DB
    async def _get_test_db():
        async with test_session_factory() as s:
            yield s
    app.dependency_overrides[get_db] = _get_test_db

    # Patch async_session for user_loader / login_handler (bypass get_db)
    import app.main as _main
    _orig_session = _main.async_session
    _main.async_session = test_session_factory

    async with test_session_factory() as session:
        yield session

    # Restore
    _main.async_session = _orig_session
    app.dependency_overrides.pop(get_db, None)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest.fixture
async def cache() -> AsyncGenerator[Cache, None]:
    """提供初始化好的 Cache 实例，并在用例前后清理限流 / KV 测试 key。"""
    c = Cache(_test_redis_config())
    await c.init()
    # 清理可能残留的 rate:* / kv:* key（防止用例间互相污染）
    await _purge_keys(c, "rate:*")
    await _purge_keys(c, "kv:*")
    yield c
    await _purge_keys(c, "rate:*")
    await _purge_keys(c, "kv:*")
    await c.close()


async def _purge_keys(c: Cache, pattern: str) -> None:
    """删除所有匹配给定 pattern 的 key。"""
    keys: list[str] = []
    async for k in c.scan_iter(match=pattern):
        keys.append(k)
    if keys:
        await c.delete(*keys)


# ============================================================
# 共享认证 fixtures（避免多个测试文件各自重复创建用户 / 获取 token）
# ============================================================


@pytest.fixture
async def admin_user(db_session):
    """创建管理员用户。"""
    user = User(
        username="admin_test",
        password_hash=hash_password("admin123"),
        role="admin",
        status="active",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def normal_user(db_session):
    """创建普通用户。"""
    user = User(
        username="user_test",
        password_hash=hash_password("user123"),
        role="user",
        status="active",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def admin_token(client, admin_user):
    """获取管理员 JWT token。"""
    resp = await client.post(
        "/token", data={"username": "admin_test", "password": "admin123"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
async def user_token(client, normal_user):
    """获取普通用户 JWT token。"""
    resp = await client.post(
        "/token", data={"username": "user_test", "password": "user123"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
async def disabled_user(db_session):
    """创建被禁用的用户。"""
    user = User(
        username="disabled_test",
        password_hash=hash_password("disabled123"),
        role="user",
        status="disabled",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# ============================================================
# 通知发送 fixtures
# ============================================================


@pytest.fixture
async def email_sender():
    """注入 DryRunSender 到 app.state.email_sender。

    ASGITransport 不触发 lifespan，notification 路由依赖
    ``app.state.email_sender``。DryRunSender 不真实发邮件，发送后可通过
    ``email_sender.sent_emails`` 断言内容。
    """
    from basic_tool.email import DryRunSender

    sender = DryRunSender()
    app.state.email_sender = sender
    yield sender
    if hasattr(app.state, "email_sender"):
        del app.state.email_sender
