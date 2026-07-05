"""Alembic 迁移环境。

从应用 ``Settings`` 读取异步数据库 URL，在 ``run_migrations_online`` 中
使用 asyncpg 异步驱动执行迁移。目标 metadata 来自应用的 ``Base``，
确保迁移生成的表结构与 ORM 定义一致。

注意：测试仍使用 ``Base.metadata.create_all`` 提速（每测建/删表），
迁移仅用于生产 / 开发的版本化 schema 演进。
"""

import asyncio
import os
import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# 将 backend/ 加入 sys.path，使 ``app`` 可被导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.database import Base  # noqa: E402
# 导入所有模型，确保它们注册到 Base.metadata。
from app.modules.kvstore.models import KvEntry, Space  # noqa: E402,F401
from app.modules.user.models import User  # noqa: E402,F401
from app.modules.metrics.models import AlertEvent, AlertRule  # noqa: E402,F401
from app.modules.notification.models import EmailLog  # noqa: E402,F401
from app.modules.storage.models import File  # noqa: E402,F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 注入运行时数据库 URL（alembic.ini 中 sqlalchemy.url 留空）。
config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """以「离线」模式生成 SQL 脚本。"""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """在给定连接上执行迁移。"""
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """以「在线」模式、使用异步引擎执行迁移。"""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
