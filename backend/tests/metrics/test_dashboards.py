"""Metrics 自定义大盘 CRUD 测试。"""

import pytest

from sqlalchemy import select

from app.modules.metrics.models import Dashboard, Panel

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ============================================================
# Dashboard CRUD
# ============================================================


async def test_list_dashboards_empty(client, admin_token):
    """空库返回空列表。"""
    resp = await client.get("/api/metrics/v1/dashboards", headers=_auth(admin_token))
    assert resp.status_code == 200
    assert resp.json() == []


async def test_create_dashboard(client, admin_token):
    """创建大盘。"""
    resp = await client.post(
        "/api/metrics/v1/dashboards",
        json={"name": "测试大盘", "description": "描述", "time_range": "6h"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "测试大盘"
    assert data["time_range"] == "6h"
    assert data["id"] is not None


async def test_create_dashboard_duplicate(client, admin_token, db_session):
    """重复名称返回 409。"""
    db_session.add(Dashboard(name="dup_dash"))
    await db_session.commit()

    resp = await client.post(
        "/api/metrics/v1/dashboards",
        json={"name": "dup_dash"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 409


async def test_get_dashboard_detail(client, admin_token, db_session):
    """获取大盘详情含 panels。"""
    dash = Dashboard(name="detail_dash")
    db_session.add(dash)
    await db_session.commit()
    await db_session.refresh(dash)

    db_session.add(Panel(dashboard_id=dash.id, title="P1", query="up", position=0))
    db_session.add(Panel(dashboard_id=dash.id, title="P2", query="cpu", position=1))
    await db_session.commit()

    resp = await client.get(
        f"/api/metrics/v1/dashboards/{dash.id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "detail_dash"
    assert len(data["panels"]) == 2
    assert data["panels"][0]["title"] == "P1"


async def test_update_dashboard(client, admin_token, db_session):
    """更新大盘。"""
    dash = Dashboard(name="update_dash")
    db_session.add(dash)
    await db_session.commit()
    await db_session.refresh(dash)

    resp = await client.put(
        f"/api/metrics/v1/dashboards/{dash.id}",
        json={"name": "updated", "time_range": "24h"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "updated"
    assert resp.json()["time_range"] == "24h"


async def test_delete_dashboard_cascade_panels(client, admin_token, db_session):
    """删除大盘级联删除 panels。"""
    dash = Dashboard(name="del_dash")
    db_session.add(dash)
    await db_session.commit()
    await db_session.refresh(dash)

    db_session.add(Panel(dashboard_id=dash.id, title="P", query="up"))
    await db_session.commit()

    resp = await client.delete(
        f"/api/metrics/v1/dashboards/{dash.id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 204

    panels = await db_session.execute(
        select(Panel).where(Panel.dashboard_id == dash.id)
    )
    assert len(panels.scalars().all()) == 0


# ============================================================
# Panel CRUD
# ============================================================


async def test_create_panel(client, admin_token, db_session):
    """给大盘添加 panel。"""
    dash = Dashboard(name="panel_dash")
    db_session.add(dash)
    await db_session.commit()
    await db_session.refresh(dash)

    resp = await client.post(
        "/api/metrics/v1/panels",
        params={"dashboard_id": dash.id},
        json={"title": "QPS", "query": "sum(rate(http_requests_total[5m]))", "chart_type": "line"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "QPS"
    assert data["dashboard_id"] == dash.id


async def test_create_panel_auto_position(client, admin_token, db_session):
    """panel position 自动递增。"""
    dash = Dashboard(name="auto_pos")
    db_session.add(dash)
    await db_session.commit()
    await db_session.refresh(dash)

    r1 = await client.post(
        "/api/metrics/v1/panels",
        params={"dashboard_id": dash.id},
        json={"title": "P1", "query": "up"},
        headers=_auth(admin_token),
    )
    r2 = await client.post(
        "/api/metrics/v1/panels",
        params={"dashboard_id": dash.id},
        json={"title": "P2", "query": "cpu"},
        headers=_auth(admin_token),
    )
    assert r1.json()["position"] == 0
    assert r2.json()["position"] == 1


async def test_update_panel(client, admin_token, db_session):
    """更新 panel。"""
    dash = Dashboard(name="upd_panel_dash")
    db_session.add(dash)
    await db_session.commit()
    await db_session.refresh(dash)

    panel = Panel(dashboard_id=dash.id, title="Old", query="up")
    db_session.add(panel)
    await db_session.commit()
    await db_session.refresh(panel)

    resp = await client.put(
        f"/api/metrics/v1/panels/{panel.id}",
        json={"title": "New", "chart_type": "area"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["title"] == "New"
    assert resp.json()["chart_type"] == "area"


async def test_delete_panel(client, admin_token, db_session):
    """删除 panel。"""
    dash = Dashboard(name="del_panel_dash")
    db_session.add(dash)
    await db_session.commit()
    await db_session.refresh(dash)

    panel = Panel(dashboard_id=dash.id, title="Del", query="up")
    db_session.add(panel)
    await db_session.commit()
    await db_session.refresh(panel)

    resp = await client.delete(
        f"/api/metrics/v1/panels/{panel.id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 204
