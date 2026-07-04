"""Metrics 告警事件查询测试。"""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.modules.metrics.models import AlertEvent, AlertRule

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_list_events_empty(client, admin_token):
    """空库返回空列表。"""
    resp = await client.get("/api/metrics/v1/events", headers=_auth(admin_token))
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0}


async def test_list_events(client, admin_token, db_session):
    """列出事件。"""
    rule = AlertRule(name="evt_rule", metric="up", condition="> 0")
    db_session.add(rule)
    await db_session.commit()
    await db_session.refresh(rule)

    for i in range(3):
        db_session.add(AlertEvent(
            rule_id=rule.id,
            rule_name="evt_rule",
            state="firing",
            value=Decimal("95.5"),
            threshold=Decimal("80"),
            severity="warning",
            fired_at=datetime.now(timezone.utc),
        ))
    await db_session.commit()

    resp = await client.get("/api/metrics/v1/events", headers=_auth(admin_token))
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3
    assert data["items"][0]["state"] == "firing"
    assert data["items"][0]["value"] == 95.5


async def test_list_events_filter_rule_id(client, admin_token, db_session):
    """按 rule_id 筛选。"""
    rule1 = AlertRule(name="r1", metric="up", condition="> 0")
    rule2 = AlertRule(name="r2", metric="up", condition="> 0")
    db_session.add_all([rule1, rule2])
    await db_session.commit()
    await db_session.refresh(rule1)
    await db_session.refresh(rule2)

    db_session.add(AlertEvent(
        rule_id=rule1.id, rule_name="r1", state="firing",
        value=Decimal("1"), threshold=Decimal("0"), severity="warning",
    ))
    db_session.add(AlertEvent(
        rule_id=rule2.id, rule_name="r2", state="ok",
        value=Decimal("0"), threshold=Decimal("1"), severity="info",
    ))
    await db_session.commit()

    resp = await client.get(
        f"/api/metrics/v1/events?rule_id={rule1.id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["rule_id"] == rule1.id


async def test_list_events_filter_state(client, admin_token, db_session):
    """按 state 筛选。"""
    rule = AlertRule(name="filter_state", metric="up", condition="> 0")
    db_session.add(rule)
    await db_session.commit()
    await db_session.refresh(rule)

    db_session.add(AlertEvent(
        rule_id=rule.id, rule_name="filter_state", state="firing",
        value=Decimal("1"), threshold=Decimal("0"), severity="critical",
    ))
    db_session.add(AlertEvent(
        rule_id=rule.id, rule_name="filter_state", state="ok",
        value=Decimal("0"), threshold=Decimal("1"), severity="info",
    ))
    await db_session.commit()

    resp = await client.get(
        "/api/metrics/v1/events?state=firing", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["state"] == "firing"


async def test_list_events_pagination(client, admin_token, db_session):
    """分页。"""
    rule = AlertRule(name="page_rule", metric="up", condition="> 0")
    db_session.add(rule)
    await db_session.commit()
    await db_session.refresh(rule)

    for i in range(5):
        db_session.add(AlertEvent(
            rule_id=rule.id, rule_name="page_rule", state="pending",
            value=Decimal(str(i)), threshold=Decimal("0"), severity="warning",
        ))
    await db_session.commit()

    resp = await client.get(
        "/api/metrics/v1/events?page=1&page_size=2", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 5
    assert len(data["items"]) == 2


async def test_events_require_auth(client):
    """未认证返回 401。"""
    resp = await client.get("/api/metrics/v1/events")
    assert resp.status_code == 401
