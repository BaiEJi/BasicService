"""BasicServices FastAPI 应用入口。

使用 basic_tool.fastapi.create_app() 创建完整服务，集成 JWT 鉴权、
Redis 缓存、PostgreSQL 数据库。启动时自动初始化表结构并确保
默认管理员账号存在。
"""

from contextlib import asynccontextmanager

from loguru import logger
from sqlalchemy import select

from basic_tool.crypto.password import hash_password, verify_password
from basic_tool.fastapi.app import create_app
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

config = settings.to_fastapi_config()
cache = Cache(settings.to_redis_config())


async def init_db() -> None:
    """创建所有注册在 Base.metadata 上的表。

    通过 run_sync 在异步驱动连接上执行同步的 create_all 调用。
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def ensure_admin() -> None:
    """启动时确保 admin 管理员账号存在。

    若 users 表中不存在 username='admin' 的记录，则使用
    settings.initial_admin_password 创建一个 role='admin'、status='active'
    的默认管理员。密码可由环境变量 INITIAL_ADMIN_PASSWORD 覆盖。
    """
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
    """根据 JWT sub 字段加载用户。

    Args:
        user_id: JWT 中的用户 ID 字符串。

    Returns:
        User 对象；用户不存在或已被禁用时返回 None。
    """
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
    """校验用户名密码，成功返回 JWT payload。

    Args:
        username: 用户名。
        password: 明文密码。

    Returns:
        成功返回 {"sub": str(user.id)}，失败或用户被禁用时返回 None。
    """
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
    """额外生命周期：初始化数据库表结构并确保管理员存在。

    Redis Cache 的 init/close 由 SDK 内置 lifespan 自动管理，
    此处仅处理业务层的数据库初始化。
    """
    await init_db()
    await ensure_admin()
    yield


app = create_app(
    config,
    cache=cache,
    user_loader=user_loader,
    login_handler=login_handler,
    routers=[users_router, spaces_router, keys_router, openapi_router,
             categories_router, members_router, subscriptions_router,
             stats_router, reminders_router],
    extra_lifespan=lifespan,
)
