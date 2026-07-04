"""CrownFlow 会员 API 测试（含聚合字段 + 创建带订阅）。"""

import pytest

from app.modules.crownflow.models import Category, Member, Subscription


pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _make_category(db_session, name="AI", icon="🤖", color="#722ed1"):
    cat = Category(name=name, icon=icon, color=color)
    db_session.add(cat)
    await db_session.commit()
    await db_session.refresh(cat)
    return cat


async def test_list_members_empty(client, admin_token):
    resp = await client.get("/api/crownflow/v1/members", headers=_auth(admin_token))
    assert resp.status_code == 200
    assert resp.json()["total"] == 0
    assert resp.json()["items"] == []


async def test_create_member_simple(client, admin_token):
    """创建会员（无订阅）。"""
    resp = await client.post(
        "/api/crownflow/v1/members",
        json={"name": "Netflix", "reminder_days": 5},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Netflix"
    assert data["reminder_days"] == 5
    assert data["status"] == "expired"
    assert data["subscription_count"] == 0
    assert data["total_spending"] == 0


async def test_create_member_with_subscription(client, admin_token, db_session):
    """创建会员时同时创建订阅。"""
    cat = await _make_category(db_session)

    resp = await client.post(
        "/api/crownflow/v1/members",
        json={
            "name": "Spotify",
            "category_id": cat.id,
            "subscription": {
                "price": "9.99",
                "currency": "USD",
                "billing_cycle": "monthly",
                "start_date": "2026-07-01",
                "end_date": "2026-08-01",
            },
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["subscription_count"] == 1
    assert data["status"] == "active"
    assert data["total_spending"] == 69.93  # 9.99 * 7.0
    assert data["latest_subscription"] is not None


async def test_create_member_empty_name(client, admin_token):
    resp = await client.post(
        "/api/crownflow/v1/members",
        json={"name": ""},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400


async def test_get_member_detail(client, admin_token, db_session):
    """会员详情包含订阅列表。"""
    cat = await _make_category(db_session)
    member = Member(name="TestMember", category_id=cat.id, reminder_days=3)
    db_session.add(member)
    await db_session.flush()
    db_session.add(Subscription(
        member_id=member.id, price="100", currency="CNY",
        billing_cycle="monthly", start_date="2026-07-01", end_date="2026-08-01",
    ))
    await db_session.commit()

    resp = await client.get(
        f"/api/crownflow/v1/members/{member.id}",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "TestMember"
    assert len(data["subscriptions"]) == 1
    assert data["subscriptions"][0]["price"] == 100


async def test_get_member_not_found(client, admin_token):
    resp = await client.get("/api/crownflow/v1/members/99999", headers=_auth(admin_token))
    assert resp.status_code == 404


async def test_update_member(client, admin_token, db_session):
    member = Member(name="Old", reminder_days=7)
    db_session.add(member)
    await db_session.commit()
    await db_session.refresh(member)

    resp = await client.put(
        f"/api/crownflow/v1/members/{member.id}",
        json={"name": "New", "notes": "updated"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "New"
    assert resp.json()["notes"] == "updated"


async def test_delete_member_cascade(client, admin_token, db_session):
    """删除会员级联删除订阅。"""
    member = Member(name="ToDelete", reminder_days=7)
    db_session.add(member)
    await db_session.flush()
    sub = Subscription(
        member_id=member.id, price="50", currency="CNY",
        billing_cycle="yearly", start_date="2026-01-01", end_date="2027-01-01",
    )
    db_session.add(sub)
    await db_session.commit()
    await db_session.refresh(member)
    sub_id = sub.id
    member_id = member.id

    resp = await client.delete(
        f"/api/crownflow/v1/members/{member_id}",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200

    # 验证订阅也被删除
    from sqlalchemy import select
    result = await db_session.execute(select(Subscription).where(Subscription.id == sub_id))
    assert result.scalar_one_or_none() is None


async def test_member_status_filter(client, admin_token, db_session):
    """status 筛选：active vs expired。"""
    from datetime import datetime
    today = datetime.now().strftime("%Y-%m-%d")

    # active member
    m1 = Member(name="Active", reminder_days=7)
    db_session.add(m1)
    await db_session.flush()
    db_session.add(Subscription(
        member_id=m1.id, price="10", currency="CNY",
        billing_cycle="monthly", start_date="2026-01-01", end_date="2099-12-31",
    ))

    # expired member
    m2 = Member(name="Expired", reminder_days=7)
    db_session.add(m2)
    await db_session.flush()
    db_session.add(Subscription(
        member_id=m2.id, price="10", currency="CNY",
        billing_cycle="monthly", start_date="2025-01-01", end_date="2025-02-01",
    ))
    await db_session.commit()

    # active filter
    resp = await client.get(
        "/api/crownflow/v1/members?status=active",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["name"] == "Active"

    # expired filter
    resp = await client.get(
        "/api/crownflow/v1/members?status=expired",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["name"] == "Expired"


async def test_member_keyword_search(client, admin_token, db_session):
    db_session.add(Member(name="Apple Music", reminder_days=7))
    db_session.add(Member(name="Google One", reminder_days=7))
    await db_session.commit()

    resp = await client.get(
        "/api/crownflow/v1/members?keyword=Apple",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 1


async def test_member_invalid_sort(client, admin_token):
    resp = await client.get(
        "/api/crownflow/v1/members?sort_by=invalid",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422
