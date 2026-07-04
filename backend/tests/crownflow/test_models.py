"""CrownFlow 模型约束测试。"""

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.crownflow.models import Category, Member, Subscription


pytestmark = pytest.mark.asyncio


async def test_category_defaults(db_session):
    cat = Category(name="Test")
    db_session.add(cat)
    await db_session.commit()
    await db_session.refresh(cat)

    assert cat.id is not None
    assert cat.created_at is not None
    assert cat.icon is None
    assert cat.color is None


async def test_category_name_unique(db_session):
    db_session.add(Category(name="Unique"))
    await db_session.commit()

    db_session.add(Category(name="Unique"))
    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_member_defaults(db_session):
    m = Member(name="TestMember")
    db_session.add(m)
    await db_session.commit()
    await db_session.refresh(m)

    assert m.id is not None
    assert m.reminder_days == 7
    assert m.created_at is not None
    assert m.updated_at is not None


async def test_member_updated_at_refreshes(db_session):
    m = Member(name="TestMember")
    db_session.add(m)
    await db_session.commit()
    await db_session.refresh(m)
    original = m.updated_at

    m.name = "Updated"
    await db_session.commit()
    await db_session.refresh(m)

    assert m.updated_at >= original


async def test_subscription_defaults(db_session):
    m = Member(name="TestMember")
    db_session.add(m)
    await db_session.flush()

    sub = Subscription(
        member_id=m.id, price="9.99", billing_cycle="monthly",
        start_date="2026-01-01", end_date="2026-02-01",
    )
    db_session.add(sub)
    await db_session.commit()
    await db_session.refresh(sub)

    assert sub.currency == "CNY"
    assert sub.level is None
    assert sub.channel is None


async def test_subscription_price_decimal(db_session):
    """price 用 Numeric(10,2) 存储。"""
    from decimal import Decimal

    m = Member(name="TestMember")
    db_session.add(m)
    await db_session.flush()

    sub = Subscription(
        member_id=m.id, price=Decimal("123.45"), currency="CNY",
        billing_cycle="yearly", start_date="2026-01-01", end_date="2027-01-01",
    )
    db_session.add(sub)
    await db_session.commit()
    await db_session.refresh(sub)

    assert sub.price == Decimal("123.45")
