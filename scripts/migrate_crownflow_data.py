"""CrownFlow 数据迁移脚本。

从 SQLite (crownflow.db) 读取数据，写入 PostgreSQL (basic_services)。
保持原始 ID，保证引用完整性。
"""

import asyncio
import sqlite3
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from sqlalchemy import text
from app.database import async_session, engine


SQLITE_PATH = Path("/home/lizy/projects/CrownFlow/backend/data/crownflow.db")


def read_sqlite():
    """读取 SQLite 全部数据。"""
    if not SQLITE_PATH.exists():
        print(f"[ERROR] SQLite 文件不存在: {SQLITE_PATH}")
        sys.exit(1)

    conn = sqlite3.connect(str(SQLITE_PATH))
    conn.row_factory = sqlite3.Row

    categories = [dict(r) for r in conn.execute("SELECT * FROM categories ORDER BY id")]
    members = [dict(r) for r in conn.execute("SELECT * FROM members ORDER BY id")]
    subscriptions = [dict(r) for r in conn.execute("SELECT * FROM subscriptions ORDER BY id")]

    conn.close()
    return categories, members, subscriptions


def parse_dt(val) -> datetime:
    """SQLite 时间字符串转 datetime。"""
    if val is None:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(val, fmt)
        except ValueError:
            continue
    return None


async def check_empty(db) -> bool:
    """检查目标表是否为空。"""
    for table in ("crownflow_categories", "crownflow_members", "crownflow_subscriptions"):
        result = await db.execute(text(f"SELECT count(*) FROM {table}"))
        if result.scalar_one() > 0:
            return False
    return True


async def migrate():
    categories, members, subscriptions = read_sqlite()
    print(f"[SQLite] 分类={len(categories)} 会员={len(members)} 订阅={len(subscriptions)}")

    async with async_session() as db:
        if not await check_empty(db):
            print("[ERROR] 目标表已有数据，跳过迁移（防止重复）")
            return

        # 迁移分类
        for cat in categories:
            await db.execute(
                text("INSERT INTO crownflow_categories (id, name, icon, color, created_at) VALUES (:id, :name, :icon, :color, :created_at)"),
                {"id": cat["id"], "name": cat["name"], "icon": cat["icon"], "color": cat["color"], "created_at": parse_dt(cat["created_at"])},
            )
        print(f"[PG] 插入 {len(categories)} 条分类")

        # 迁移会员
        for m in members:
            await db.execute(
                text("INSERT INTO crownflow_members (id, name, category_id, notes, reminder_days, created_at, updated_at) VALUES (:id, :name, :category_id, :notes, :reminder_days, :created_at, :updated_at)"),
                {"id": m["id"], "name": m["name"], "category_id": m["category_id"], "notes": m["notes"],
                 "reminder_days": m["reminder_days"], "created_at": parse_dt(m["created_at"]), "updated_at": parse_dt(m["updated_at"])},
            )
        print(f"[PG] 插入 {len(members)} 条会员")

        # 迁移订阅
        for s in subscriptions:
            await db.execute(
                text("""INSERT INTO crownflow_subscriptions
                    (id, member_id, level, price, currency, billing_cycle, custom_days, start_date, end_date, channel, notes, created_at, updated_at)
                    VALUES (:id, :member_id, :level, :price, :currency, :billing_cycle, :custom_days, :start_date, :end_date, :channel, :notes, :created_at, :updated_at)"""),
                {"id": s["id"], "member_id": s["member_id"], "level": s["level"], "price": Decimal(str(s["price"])),
                 "currency": s["currency"], "billing_cycle": s["billing_cycle"], "custom_days": s["custom_days"],
                 "start_date": s["start_date"], "end_date": s["end_date"], "channel": s["channel"], "notes": s["notes"],
                 "created_at": parse_dt(s["created_at"]), "updated_at": parse_dt(s["updated_at"])},
            )
        print(f"[PG] 插入 {len(subscriptions)} 条订阅")

        await db.commit()

        # 修正 PG 自增序列（迁移插入了显式 ID，序列需同步）
        for table in ("crownflow_categories", "crownflow_members", "crownflow_subscriptions"):
            await db.execute(
                text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), COALESCE(MAX(id), 0) + 1, false) FROM {table}")
            )
        await db.commit()

        # 验证
        for table, expected in [("crownflow_categories", len(categories)), ("crownflow_members", len(members)), ("crownflow_subscriptions", len(subscriptions))]:
            result = await db.execute(text(f"SELECT count(*) FROM {table}"))
            actual = result.scalar_one()
            status = "OK" if actual == expected else "MISMATCH"
            print(f"[验证] {table}: {actual} 行 ({status})")

    await engine.dispose()
    print("[完成] 数据迁移成功")


if __name__ == "__main__":
    asyncio.run(migrate())
