"""数据库重建脚本。

删除并重新创建 basic_services 数据库。用于开发环境下重建表结构。
警告：此操作不可逆，会删除所有数据。
"""

import asyncio
import sys
from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.config import settings


async def recreate_db() -> None:
    """连接 PostgreSQL 服务器（postgres 默认库），删除并重建业务数据库。"""
    conn = await asyncpg.connect(
        host=settings.pg_host,
        port=settings.pg_port,
        user=settings.pg_user,
        password=settings.pg_password,
        database="postgres",
    )
    try:
        await conn.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = $1 AND pid <> pg_backend_pid()",
            settings.pg_database,
        )
        await conn.execute(f'DROP DATABASE IF EXISTS "{settings.pg_database}"')
        print(f'[recreate_db] 已删除数据库: {settings.pg_database}')
        await conn.execute(f'CREATE DATABASE "{settings.pg_database}"')
        print(f'[recreate_db] 已创建数据库: {settings.pg_database}')
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(recreate_db())
