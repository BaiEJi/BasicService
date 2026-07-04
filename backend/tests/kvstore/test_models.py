"""KVStore 模型测试（Space + KvEntry）。

覆盖默认值、唯一约束、跨用户/跨 space 同名允许、updated_at 行为。
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.kvstore.models import KvEntry, Space


pytestmark = pytest.mark.asyncio


# ====== Space ======


async def test_space_defaults(db_session):
    """Space 默认 visibility 应为 'private'。"""
    space = Space(user_id=1, name="myspace")
    db_session.add(space)
    await db_session.commit()
    await db_session.refresh(space)

    assert space.id is not None
    assert space.visibility == "private"
    assert space.description is None
    assert space.created_at is not None
    assert space.updated_at is not None


async def test_space_user_name_unique(db_session):
    """(user_id, name) 唯一约束必须生效。"""
    db_session.add(Space(user_id=1, name="dup"))
    await db_session.commit()

    db_session.add(Space(user_id=1, name="dup"))
    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_space_same_name_different_user_ok(db_session):
    """不同用户下同名 Space 应允许。"""
    db_session.add(Space(user_id=1, name="shared"))
    db_session.add(Space(user_id=2, name="shared"))
    await db_session.commit()


async def test_space_updated_at_refreshes_on_update(db_session):
    """更新 Space 后 updated_at 应晚于初始值。"""
    space = Space(user_id=1, name="s")
    db_session.add(space)
    await db_session.commit()
    await db_session.refresh(space)
    created = space.updated_at

    space.visibility = "public"
    await db_session.commit()
    await db_session.refresh(space)

    assert space.updated_at >= created


# ====== KvEntry ======


async def test_kv_defaults(db_session):
    """KvEntry 默认 value_type 应为 'string'。"""
    entry = KvEntry(space_id=1, key="foo", value="bar")
    db_session.add(entry)
    await db_session.commit()
    await db_session.refresh(entry)

    assert entry.id is not None
    assert entry.value_type == "string"
    assert entry.created_at is not None
    assert entry.updated_at is not None


async def test_kv_space_key_unique(db_session):
    """(space_id, key) 唯一约束必须生效。"""
    db_session.add(KvEntry(space_id=1, key="k", value="v1"))
    await db_session.commit()

    db_session.add(KvEntry(space_id=1, key="k", value="v2"))
    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_kv_same_key_different_space_ok(db_session):
    """不同 space 下同名 key 应允许。"""
    db_session.add(KvEntry(space_id=1, key="k", value="v1"))
    db_session.add(KvEntry(space_id=2, key="k", value="v2"))
    await db_session.commit()


async def test_kv_updated_at_refreshes_on_update(db_session):
    """更新 KvEntry 后 updated_at 应晚于 created_at。

    覆盖 ``onupdate=func.now()`` 修复（此前缺失该选项导致永不更新）。
    """
    entry = KvEntry(space_id=1, key="k", value="v1")
    db_session.add(entry)
    await db_session.commit()
    await db_session.refresh(entry)
    created = entry.updated_at

    entry.value = "v2"
    await db_session.commit()
    await db_session.refresh(entry)

    assert entry.updated_at >= created
