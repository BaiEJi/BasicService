"""CrownFlow 分类 API 测试。"""

import pytest

from app.modules.crownflow.models import Category


pytestmark = pytest.mark.asyncio

AUTH = {}


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_list_categories_empty(client, admin_token):
    """空库时返回空列表。"""
    resp = await client.get("/api/crownflow/v1/categories", headers=_auth(admin_token))
    assert resp.status_code == 200
    assert resp.json() == []


async def test_create_category(client, admin_token):
    """创建分类。"""
    resp = await client.post(
        "/api/crownflow/v1/categories",
        json={"name": "视频", "icon": "🎬", "color": "#FF0000"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "视频"
    assert data["icon"] == "🎬"
    assert data["color"] == "#FF0000"
    assert data["id"] is not None


async def test_create_category_duplicate(client, admin_token):
    """重复名称返回 409。"""
    await client.post(
        "/api/crownflow/v1/categories",
        json={"name": "音乐"},
        headers=_auth(admin_token),
    )
    resp = await client.post(
        "/api/crownflow/v1/categories",
        json={"name": "音乐"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 409


async def test_create_category_empty_name(client, admin_token):
    """空名称返回 400。"""
    resp = await client.post(
        "/api/crownflow/v1/categories",
        json={"name": ""},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400


async def test_create_category_too_long(client, admin_token):
    """超长名称返回 422。"""
    resp = await client.post(
        "/api/crownflow/v1/categories",
        json={"name": "x" * 51},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


async def test_update_category(client, admin_token):
    """更新分类。"""
    create = await client.post(
        "/api/crownflow/v1/categories",
        json={"name": "原名称"},
        headers=_auth(admin_token),
    )
    cat_id = create.json()["id"]

    resp = await client.put(
        f"/api/crownflow/v1/categories/{cat_id}",
        json={"name": "新名称", "color": "#00FF00"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "新名称"
    assert resp.json()["color"] == "#00FF00"


async def test_update_category_not_found(client, admin_token):
    """更新不存在的分类返回 404。"""
    resp = await client.put(
        "/api/crownflow/v1/categories/99999",
        json={"name": "x"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 404


async def test_delete_category(client, admin_token):
    """删除分类。"""
    create = await client.post(
        "/api/crownflow/v1/categories",
        json={"name": "待删除"},
        headers=_auth(admin_token),
    )
    cat_id = create.json()["id"]

    resp = await client.delete(
        f"/api/crownflow/v1/categories/{cat_id}",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


async def test_delete_category_with_members(client, admin_token, db_session):
    """有关联会员时拒绝删除。"""
    from app.modules.crownflow.models import Category, Member

    cat = Category(name="有会员的分类")
    db_session.add(cat)
    await db_session.commit()
    await db_session.refresh(cat)

    member = Member(name="test", category_id=cat.id)
    db_session.add(member)
    await db_session.commit()

    resp = await client.delete(
        f"/api/crownflow/v1/categories/{cat.id}",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400
