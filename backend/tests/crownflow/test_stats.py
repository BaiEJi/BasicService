"""CrownFlow 统计 API 测试。"""

import pytest

from app.modules.crownflow.models import Category, Member, Subscription


pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _seed_data(db_session):
    """创建测试数据：2 分类、3 会员、4 订阅。"""
    cat1 = Category(name="AI", icon="🤖", color="#722ed1")
    cat2 = Category(name="视频", icon="🎬", color="#ed5c64")
    db_session.add_all([cat1, cat2])
    await db_session.flush()

    m1 = Member(name="Claude", category_id=cat1.id, reminder_days=7)
    m2 = Member(name="ChatGPT", category_id=cat1.id, reminder_days=7)
    m3 = Member(name="Netflix", category_id=cat2.id, reminder_days=7)
    db_session.add_all([m1, m2, m3])
    await db_session.flush()

    subs = [
        Subscription(member_id=m1.id, price="20", currency="USD", billing_cycle="monthly",
                     start_date="2026-01-01", end_date="2099-12-31"),
        Subscription(member_id=m2.id, price="99", currency="CNY", billing_cycle="monthly",
                     start_date="2025-01-01", end_date="2025-02-01"),  # expired
        Subscription(member_id=m3.id, price="88", currency="CNY", billing_cycle="yearly",
                     start_date="2026-01-01", end_date="2099-12-31"),
        Subscription(member_id=m3.id, price="50", currency="CNY", billing_cycle="monthly",
                     start_date="2025-01-01", end_date="2025-03-31"),  # expired
    ]
    db_session.add_all(subs)
    await db_session.commit()


async def test_overview(client, admin_token, db_session):
    await _seed_data(db_session)

    resp = await client.get("/api/crownflow/v1/stats/overview", headers=_auth(admin_token))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_members"] == 3
    assert data["active_members"] == 2  # Claude + Netflix active, ChatGPT expired
    assert data["monthly_spending"] > 0
    assert data["yearly_spending"] > 0


async def test_spending(client, admin_token, db_session):
    await _seed_data(db_session)

    resp = await client.get(
        "/api/crownflow/v1/stats/spending?start_date=2026-01-01&end_date=2026-12-31",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] > 0
    assert data["daily_average"] > 0
    assert len(data["categories"]) > 0
    assert "CNY" in data["by_currency"] or "USD" in data["by_currency"]


async def test_spending_missing_dates(client, admin_token):
    """缺少日期参数。"""
    resp = await client.get("/api/crownflow/v1/stats/spending", headers=_auth(admin_token))
    assert resp.status_code == 422  # FastAPI Query required


async def test_spending_bad_range(client, admin_token):
    resp = await client.get(
        "/api/crownflow/v1/stats/spending?start_date=2026-12-01&end_date=2026-01-01",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400


async def test_by_category(client, admin_token, db_session):
    await _seed_data(db_session)

    resp = await client.get(
        "/api/crownflow/v1/stats/by-category?start_date=2026-01-01&end_date=2026-12-31",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] > 0
    assert len(data["categories"]) >= 1
    # 明细存在
    if data["categories"]:
        assert "details" in data["categories"][0]


async def test_category_summary(client, admin_token, db_session):
    await _seed_data(db_session)

    resp = await client.get("/api/crownflow/v1/stats/category-summary", headers=_auth(admin_token))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_monthly"] > 0
    assert data["total_yearly"] > 0
    assert len(data["categories"]) >= 1


async def test_trend_month(client, admin_token, db_session):
    await _seed_data(db_session)

    resp = await client.get(
        "/api/crownflow/v1/stats/trend?start_date=2026-01-01&end_date=2026-07-31&granularity=month",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["trend"]) == 7  # Jan-Jul


async def test_trend_day(client, admin_token, db_session):
    await _seed_data(db_session)

    resp = await client.get(
        "/api/crownflow/v1/stats/trend?start_date=2026-07-01&end_date=2026-07-03&granularity=day",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert len(resp.json()["trend"]) == 3


async def test_trend_invalid_granularity(client, admin_token):
    resp = await client.get(
        "/api/crownflow/v1/stats/trend?start_date=2026-01-01&end_date=2026-07-31&granularity=hour",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


async def test_reminders_upcoming(client, admin_token, db_session):
    """到期提醒。"""
    cat = Category(name="Test", icon="T", color="#000")
    db_session.add(cat)
    await db_session.flush()

    m = Member(name="ExpiringSoon", category_id=cat.id, reminder_days=30)
    db_session.add(m)
    await db_session.flush()

    # 即将到期（30天后）
    from datetime import datetime, timedelta
    end = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
    start = datetime.now().strftime("%Y-%m-%d")

    db_session.add(Subscription(
        member_id=m.id, price="10", currency="CNY",
        billing_cycle="monthly", start_date=start, end_date=end,
    ))
    await db_session.commit()

    resp = await client.get("/api/crownflow/v1/reminders/upcoming", headers=_auth(admin_token))
    assert resp.status_code == 200
    assert resp.json()["reminders"] is not None


async def test_reminders_all(client, admin_token, db_session):
    await _seed_data(db_session)

    resp = await client.get("/api/crownflow/v1/reminders/all", headers=_auth(admin_token))
    assert resp.status_code == 200
    assert resp.json()["reminders"] is not None
