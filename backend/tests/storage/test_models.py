"""Storage 数据模型测试。

验证表结构、唯一约束。
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.storage.models import File


async def test_create_file(db_session):
    """创建文件记录，字段正确持久化。"""
    f = File(
        user_id=1,
        storage_key="1/abc123.txt",
        filename="hello.txt",
        content_type="text/plain",
        size=11,
        description="test file",
    )
    db_session.add(f)
    await db_session.commit()
    await db_session.refresh(f)

    assert f.id is not None
    assert f.user_id == 1
    assert f.storage_key == "1/abc123.txt"
    assert f.filename == "hello.txt"
    assert f.content_type == "text/plain"
    assert f.size == 11
    assert f.description == "test file"
    assert f.created_at is not None
    assert f.updated_at is not None


async def test_unique_user_filename(db_session):
    """同一用户下文件名唯一，不同用户可重名。"""
    f1 = File(user_id=1, storage_key="1/a.txt", filename="dup.txt", size=1)
    f2 = File(user_id=1, storage_key="1/b.txt", filename="dup.txt", size=1)
    db_session.add(f1)
    await db_session.commit()

    db_session.add(f2)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # 不同用户可以同名
    f3 = File(user_id=2, storage_key="2/c.txt", filename="dup.txt", size=1)
    db_session.add(f3)
    await db_session.commit()


async def test_nullable_fields(db_session):
    """content_type 和 description 可为 None。"""
    f = File(
        user_id=1,
        storage_key="1/x.bin",
        filename="no_type.bin",
        content_type=None,
        size=0,
        description=None,
    )
    db_session.add(f)
    await db_session.commit()
    await db_session.refresh(f)
    assert f.content_type is None
    assert f.description is None
