"""BasicServices FastAPI 应用入口。

使用 basic_tool.fastapi.create_app() 创建完整服务，集成 JWT 鉴权、
Redis 缓存、PostgreSQL 数据库。启动时自动初始化表结构并确保
默认管理员账号存在。

Metrics 管道（Producer → Redis Stream → Consumer → VictoriaMetrics）
在 extra_lifespan 中手动 init/close。
"""

import asyncio
from contextlib import asynccontextmanager

from loguru import logger
from sqlalchemy import select

from basic_tool.crypto.password import hash_password, verify_password
from basic_tool.fastapi.app import create_app
from basic_tool.metrics import (
    AlertEvaluator,
    MetricsProducer,
    MetricsReader,
    MetricsWriter,
    StreamConsumer,
)
from basic_tool.redis.client import Cache

from app.config import settings
from app.database import Base, async_session, engine
from app.modules.user import User, users_router  # noqa: F401 — 确保模型注册到 Base.metadata
from app.modules.kvstore import keys_router, openapi_router, spaces_router
from app.modules.crownflow import (  # noqa: F401 — 确保模型注册到 Base.metadata
    categories_router,
    members_router,
    reminders_router,
    stats_router,
    subscriptions_router,
)
from app.modules.metrics import (  # noqa: F401 — 确保模型注册到 Base.metadata
    dashboard_router,
    events_router,
    pipeline_router,
    query_router,
    rules_router,
)

# ── 模块级对象创建（只存引用，不触发网络连接）──
metrics_config = settings.to_metrics_config()
cache = Cache(settings.to_redis_config())

producer = MetricsProducer(metrics_config, cache)
writer = MetricsWriter(metrics_config, cache=cache)
consumer = StreamConsumer(metrics_config, cache, writer)
reader = MetricsReader(metrics_config)
alerter = AlertEvaluator()

config = settings.to_fastapi_config(metrics=producer)


async def init_db() -> None:
    """创建所有注册在 Base.metadata 上的表。"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def ensure_admin() -> None:
    """启动时确保 admin 管理员账号存在。"""
    async with async_session() as session:
        result = await session.execute(select(User).where(User.username == "admin"))
        if result.scalar_one_or_none() is None:
            session.add(
                User(
                    username="admin",
                    password_hash=hash_password(settings.initial_admin_password),
                    role="admin",
                    status="active",
                )
            )
            await session.commit()
            logger.info("已创建默认管理员账号 admin")


async def user_loader(user_id: str):
    """根据 JWT sub 字段加载用户。"""
    async with async_session() as session:
        result = await session.execute(select(User).where(User.id == int(user_id)))
        user = result.scalar_one_or_none()
        if user is None:
            return None
        if user.status != "active":
            logger.warning("禁用用户的有效 JWT", user_id=user_id)
            return None
        return user


async def login_handler(username: str, password: str) -> dict | None:
    """校验用户名密码，成功返回 JWT payload。"""
    async with async_session() as session:
        result = await session.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        if user is None or not verify_password(password, user.password_hash):
            return None
        if user.status != "active":
            logger.warning("禁用用户尝试登录", username=username)
            return None
        logger.info("用户登录成功", username=username, user_id=user.id)
        return {"sub": str(user.id)}


@asynccontextmanager
async def lifespan(app):
    """额外生命周期：DB + Metrics 管道 init/close。

    Redis Cache 的 init/close 由 SDK 内置 lifespan 自动管理（先于本函数），
    此处处理业务层和 Metrics 管道。
    """
    # ── STARTUP ──
    await init_db()
    await ensure_admin()

    await writer.init()
    await producer.init()
    await consumer.init()
    await reader.init()

    app.state.producer = producer
    app.state.consumer = consumer
    app.state.writer = writer
    app.state.reader = reader
    app.state.alerter = alerter

    from app.modules.metrics.evaluator import alert_eval_loop

    alert_task = asyncio.create_task(
        alert_eval_loop(alerter, reader, settings.metrics_alert_interval)
    )

    logger.info("Metrics 管道已启动")
    yield

    # ── SHUTDOWN（反向关闭）──
    alert_task.cancel()
    try:
        await alert_task
    except asyncio.CancelledError:
        pass

    await consumer.close()
    await producer.close()
    await writer.close()
    await reader.close()
    logger.info("Metrics 管道已关闭")


app = create_app(
    config,
    cache=cache,
    user_loader=user_loader,
    login_handler=login_handler,
    routers=[
        users_router,
        spaces_router,
        keys_router,
        openapi_router,
        categories_router,
        members_router,
        subscriptions_router,
        stats_router,
        reminders_router,
        rules_router,
        events_router,
        pipeline_router,
        query_router,
        dashboard_router,
    ],
    extra_lifespan=lifespan,
)
