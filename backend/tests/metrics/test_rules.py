"""Metrics 告警规则 CRUD 测试。"""

import pytest

from app.modules.metrics.models import AlertRule

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ============================================================
# List
# ============================================================


async def test_list_rules_empty(client, admin_token):
    """空库时返回空列表。"""
    resp = await client.get("/api/metrics/v1/rules", headers=_auth(admin_token))
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0}


async def test_list_rules_pagination(client, admin_token, db_session):
    """分页正确。"""
    for i in range(5):
        db_session.add(AlertRule(
            name=f"rule_{i}", metric="up", condition="> 0",
        ))
    await db_session.commit()

    resp = await client.get(
        "/api/metrics/v1/rules?page=1&page_size=3", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 5
    assert len(data["items"]) == 3


async def test_list_rules_filter_enabled(client, admin_token, db_session):
    """enabled 过滤。"""
    db_session.add(AlertRule(name="enabled_rule", metric="up", condition="> 0", enabled=True))
    db_session.add(AlertRule(name="disabled_rule", metric="up", condition="> 0", enabled=False))
    await db_session.commit()

    resp = await client.get(
        "/api/metrics/v1/rules?enabled=true", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["name"] == "enabled_rule"


async def test_list_requires_auth(client):
    """未认证返回 401。"""
    resp = await client.get("/api/metrics/v1/rules")
    assert resp.status_code == 401


# ============================================================
# Create
# ============================================================


async def test_create_rule(client, admin_token):
    """创建规则。"""
    resp = await client.post(
        "/api/metrics/v1/rules",
        json={
            "name": "high_cpu",
            "description": "CPU 过高",
            "metric": "rate(http_requests_total[5m])",
            "condition": "> 80",
            "duration": "5m",
            "cooldown": "10m",
            "severity": "critical",
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "high_cpu"
    assert data["metric"] == "rate(http_requests_total[5m])"
    assert data["condition"] == "> 80"
    assert data["severity"] == "critical"
    assert data["enabled"] is True
    assert data["id"] is not None


async def test_create_rule_duplicate(client, admin_token, db_session):
    """重复名称返回 409。"""
    db_session.add(AlertRule(name="dup_rule", metric="up", condition="> 0"))
    await db_session.commit()

    resp = await client.post(
        "/api/metrics/v1/rules",
        json={"name": "dup_rule", "metric": "up", "condition": "> 0"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 409


async def test_create_rule_empty_name(client, admin_token):
    """空名称返回 400。"""
    resp = await client.post(
        "/api/metrics/v1/rules",
        json={"name": "", "metric": "up", "condition": "> 0"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400


async def test_create_rule_invalid_condition(client, admin_token):
    """非法条件格式返回 400。"""
    resp = await client.post(
        "/api/metrics/v1/rules",
        json={"name": "bad", "metric": "up", "condition": "xxx"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400


async def test_create_rule_default_values(client, admin_token):
    """默认值正确。"""
    resp = await client.post(
        "/api/metrics/v1/rules",
        json={"name": "defaults", "metric": "up", "condition": "> 0"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["duration"] == "5m"
    assert data["cooldown"] == "10m"
    assert data["severity"] == "warning"
    assert data["enabled"] is True


# ============================================================
# Get
# ============================================================


async def test_get_rule(client, admin_token, db_session):
    """获取规则详情。"""
    rule = AlertRule(name="get_test", metric="up", condition="> 0")
    db_session.add(rule)
    await db_session.commit()
    await db_session.refresh(rule)

    resp = await client.get(
        f"/api/metrics/v1/rules/{rule.id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "get_test"


async def test_get_rule_not_found(client, admin_token):
    """不存在的规则返回 404。"""
    resp = await client.get(
        "/api/metrics/v1/rules/99999", headers=_auth(admin_token)
    )
    assert resp.status_code == 404


# ============================================================
# Update
# ============================================================


async def test_update_rule(client, admin_token, db_session):
    """更新规则。"""
    rule = AlertRule(name="update_test", metric="up", condition="> 0")
    db_session.add(rule)
    await db_session.commit()
    await db_session.refresh(rule)

    resp = await client.put(
        f"/api/metrics/v1/rules/{rule.id}",
        json={"condition": ">= 50", "severity": "critical"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["condition"] == ">= 50"
    assert data["severity"] == "critical"
    assert data["name"] == "update_test"


async def test_update_rule_name_conflict(client, admin_token, db_session):
    """更新名称到已存在的名称返回 409。"""
    db_session.add(AlertRule(name="existing", metric="up", condition="> 0"))
    rule = AlertRule(name="to_rename", metric="up", condition="> 0")
    db_session.add(rule)
    await db_session.commit()
    await db_session.refresh(rule)

    resp = await client.put(
        f"/api/metrics/v1/rules/{rule.id}",
        json={"name": "existing"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 409


async def test_update_rule_not_found(client, admin_token):
    """更新不存在的规则返回 404。"""
    resp = await client.put(
        "/api/metrics/v1/rules/99999",
        json={"condition": "> 10"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 404


# ============================================================
# Delete
# ============================================================


async def test_delete_rule(client, admin_token, db_session):
    """删除规则。"""
    rule = AlertRule(name="delete_test", metric="up", condition="> 0")
    db_session.add(rule)
    await db_session.commit()
    await db_session.refresh(rule)

    resp = await client.delete(
        f"/api/metrics/v1/rules/{rule.id}", headers=_auth(admin_token)
    )
    assert resp.status_code == 204

    resp2 = await client.get(
        f"/api/metrics/v1/rules/{rule.id}", headers=_auth(admin_token)
    )
    assert resp2.status_code == 404


async def test_delete_rule_not_found(client, admin_token):
    """删除不存在的规则返回 404。"""
    resp = await client.delete(
        "/api/metrics/v1/rules/99999", headers=_auth(admin_token)
    )
    assert resp.status_code == 404


# ============================================================
# Toggle
# ============================================================


async def test_toggle_rule(client, admin_token, db_session):
    """切换规则启停。"""
    rule = AlertRule(name="toggle_test", metric="up", condition="> 0", enabled=True)
    db_session.add(rule)
    await db_session.commit()
    await db_session.refresh(rule)

    resp = await client.patch(
        f"/api/metrics/v1/rules/{rule.id}/toggle", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    assert resp.json()["enabled"] is False

    resp2 = await client.patch(
        f"/api/metrics/v1/rules/{rule.id}/toggle", headers=_auth(admin_token)
    )
    assert resp2.json()["enabled"] is True


# ============================================================
# State
# ============================================================


async def test_get_rule_state_no_alerter(client, admin_token, db_session):
    """alerter 未设置时返回 ok。"""
    rule = AlertRule(name="state_test", metric="up", condition="> 0")
    db_session.add(rule)
    await db_session.commit()
    await db_session.refresh(rule)

    resp = await client.get(
        f"/api/metrics/v1/rules/{rule.id}/state", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    assert resp.json()["state"] == "ok"
