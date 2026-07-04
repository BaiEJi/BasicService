"""CrownFlow 订阅 API 测试。"""

import pytest

from app.modules.crownflow.models import Member, Subscription


pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _make_member(db_session, name="TestMember"):
    m = Member(name=name, reminder_days=7)
    db_session.add(m)
    await db_session.commit()
    await db_session.refresh(m)
    return m


async def test_create_subscription(client, admin_token, db_session):
    member = await _make_member(db_session)

    resp = await client.post(
        f"/api/crownflow/v1/members/{member.id}/subscriptions",
        json={
            "price": "99.5",
            "currency": "CNY",
            "billing_cycle": "yearly",
            "start_date": "2026-01-01",
            "end_date": "2027-01-01",
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    assert resp.json()["price"] == 99.5
    assert resp.json()["billing_cycle"] == "yearly"


async def test_create_subscription_custom_days(client, admin_token, db_session):
    """custom 周期必须有 custom_days。"""
    member = await _make_member(db_session)

    # 缺 custom_days → 400
    resp = await client.post(
        f"/api/crownflow/v1/members/{member.id}/subscriptions",
        json={"price": "10", "billing_cycle": "custom", "start_date": "2026-01-01", "end_date": "2026-02-01"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400

    # 有 custom_days → 成功
    resp = await client.post(
        f"/api/crownflow/v1/members/{member.id}/subscriptions",
        json={"price": "10", "billing_cycle": "custom", "custom_days": 30, "start_date": "2026-01-01", "end_date": "2026-02-01"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    assert resp.json()["custom_days"] == 30


async def test_create_subscription_negative_price(client, admin_token, db_session):
    """负数价格返回 422。"""
    member = await _make_member(db_session)

    resp = await client.post(
        f"/api/crownflow/v1/members/{member.id}/subscriptions",
        json={"price": "-10", "billing_cycle": "monthly", "start_date": "2026-01-01", "end_date": "2026-02-01"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


async def test_create_subscription_bad_date_range(client, admin_token, db_session):
    """开始日期大于结束日期。"""
    member = await _make_member(db_session)

    resp = await client.post(
        f"/api/crownflow/v1/members/{member.id}/subscriptions",
        json={"price": "10", "billing_cycle": "monthly", "start_date": "2026-03-01", "end_date": "2026-02-01"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400


async def test_list_subscriptions(client, admin_token, db_session):
    member = await _make_member(db_session)
    db_session.add(Subscription(
        member_id=member.id, price="10", currency="CNY",
        billing_cycle="monthly", start_date="2026-01-01", end_date="2026-02-01",
    ))
    db_session.add(Subscription(
        member_id=member.id, price="20", currency="USD",
        billing_cycle="yearly", start_date="2025-01-01", end_date="2025-06-01",
    ))
    await db_session.commit()

    resp = await client.get(
        f"/api/crownflow/v1/members/{member.id}/subscriptions",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 2


async def test_list_subscriptions_status_filter(client, admin_token, db_session):
    """active/expired 筛选。"""
    member = await _make_member(db_session)
    db_session.add(Subscription(
        member_id=member.id, price="10", currency="CNY",
        billing_cycle="monthly", start_date="2026-07-01", end_date="2099-12-31",
    ))
    db_session.add(Subscription(
        member_id=member.id, price="20", currency="CNY",
        billing_cycle="monthly", start_date="2025-01-01", end_date="2025-02-01",
    ))
    await db_session.commit()

    resp = await client.get(
        f"/api/crownflow/v1/members/{member.id}/subscriptions?status=active",
        headers=_auth(admin_token),
    )
    assert resp.json()["total"] == 1

    resp = await client.get(
        f"/api/crownflow/v1/members/{member.id}/subscriptions?status=expired",
        headers=_auth(admin_token),
    )
    assert resp.json()["total"] == 1


async def test_update_subscription(client, admin_token, db_session):
    member = await _make_member(db_session)
    sub = Subscription(
        member_id=member.id, price="10", currency="CNY",
        billing_cycle="monthly", start_date="2026-01-01", end_date="2026-02-01",
    )
    db_session.add(sub)
    await db_session.commit()
    await db_session.refresh(sub)

    resp = await client.put(
        f"/api/crownflow/v1/subscriptions/{sub.id}",
        json={"price": "15.5", "level": "Pro"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["price"] == 15.5
    assert resp.json()["level"] == "Pro"


async def test_delete_subscription(client, admin_token, db_session):
    member = await _make_member(db_session)
    sub = Subscription(
        member_id=member.id, price="10", currency="CNY",
        billing_cycle="monthly", start_date="2026-01-01", end_date="2026-02-01",
    )
    db_session.add(sub)
    await db_session.commit()
    await db_session.refresh(sub)

    resp = await client.delete(
        f"/api/crownflow/v1/subscriptions/{sub.id}",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True
