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
from basic_tool.email import DryRunSender, EmailSender, SmtpSender
from basic_tool.fastapi.app import create_app
from basic_tool.http_client import HttpClient, HttpConfig
from basic_tool.metric_consumer import (
    AlertEvaluator,
    MetricsReader,
    MetricsWriter,
    StreamConsumer,
)
from basic_tool.metric_producer import MetricsProducer
from basic_tool.redis.client import Cache
from basic_tool.storage import Storage

from app.config import settings
from app.database import Base, async_session, engine
from app.modules.user import User, users_router  # noqa: F401 — 确保模型注册到 Base.metadata
from app.modules.crypto import (  # noqa: F401 — 确保模型注册到 Base.metadata
    CryptoVaultRecord,
    tools_router,
    vault_router,
)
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
    dashboards_router,
    events_router,
    panels_router,
    pipeline_router,
    query_router,
    rules_router,
)
from app.modules.notification import emails_router  # noqa: F401 — 确保模型注册到 Base.metadata
from app.modules.storage import files_router, quota_router  # noqa: F401 — 确保模型注册到 Base.metadata

# ── 模块级对象创建（只存引用，不触发网络连接）──
producer_config = settings.to_producer_config()
consumer_config = settings.to_consumer_config()
cache = Cache(settings.to_redis_config())

# VM 专用 HttpClient（metrics=None 避免反馈循环）
vm_http = HttpClient(HttpConfig(base_url=settings.vm_url, metrics=None, log_requests=False))

producer = MetricsProducer(producer_config, cache)
writer = MetricsWriter(consumer_config, cache, vm_http)
consumer = StreamConsumer(consumer_config, cache, writer)
reader = MetricsReader(consumer_config, vm_http)
alerter = AlertEvaluator()

storage = Storage(settings.to_storage_config())

# 邮件发送者：dry_run 模式用 DryRunSender（不真实发送）；SMTP 配置完整时
# 用 SmtpSender；两者都未配置时为 None，通知端点将返回 503。
# SmtpSender 仅保存配置，不在构造时建连；首次 send 时由 SDK 懒连接。
email_sender: EmailSender | None = None
if settings.email_dry_run:
    email_sender = DryRunSender()
    logger.info("邮件发送器：DryRunSender（测试模式）")
elif settings.email_enabled:
    email_sender = SmtpSender(settings.to_email_config())
    logger.info(
        "邮件发送器：SmtpSender | host={} port={}",
        settings.smtp_host,
        settings.smtp_port,
    )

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

    await storage.init()
    app.state.storage = storage

    # EmailSender 不需要显式 init（SmtpSender 首次 send 时懒连接，
    # DryRunSender 无状态）。仅在已创建时挂到 app.state 供路由读取。
    if email_sender is not None:
        app.state.email_sender = email_sender

    await vm_http.init()
    await producer.init()
    await consumer.init()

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
    await vm_http.close()
    await storage.close()

    # SmtpSender 需要 close 释放持久连接；DryRunSender 无 close 必需，
    # 但 SDK 提供同名方法，安全调用。
    if email_sender is not None and hasattr(email_sender, "close"):
        await email_sender.close()

    logger.info("Metrics 管道已关闭")


app = create_app(
    config,
    cache=cache,
    user_loader=user_loader,
    login_handler=login_handler,
    routers=[
        users_router,
        vault_router,
        tools_router,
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
        dashboards_router,
        panels_router,
        files_router,
        quota_router,
        emails_router,
    ],
    extra_lifespan=lifespan,
)
