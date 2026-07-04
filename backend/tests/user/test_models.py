"""User 模型测试。

覆盖默认值、唯一约束、可选字段写入、updated_at 行为。
使用真实 PostgreSQL（asyncpg），每测试创建/销毁表结构保证隔离。
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.user.models import User


pytestmark = pytest.mark.asyncio


async def test_user_defaults(db_session):
    """User 省略可选字段时应填充策略默认值。"""
    user = User(username="alice", password_hash="hash")
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    assert user.id is not None
    assert user.role == "user"
    assert user.status == "active"
    assert user.created_at is not None
    assert user.updated_at is None
    assert user.email is None
    assert user.phone is None
    assert user.avatar is None


async def test_user_username_unique(db_session):
    """重复 username 必须抛出 IntegrityError。"""
    db_session.add(User(username="bob", password_hash="h1"))
    await db_session.commit()

    db_session.add(User(username="bob", password_hash="h2"))
    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_user_optional_fields(db_session):
    """User 可选 profile 字段（email/phone/avatar）应可写入并读回。"""
    user = User(
        username="carol",
        password_hash="h",
        email="c@e.com",
        phone="123",
        avatar="http://a.com/x.png",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    assert user.email == "c@e.com"
    assert user.phone == "123"
    assert user.avatar == "http://a.com/x.png"
