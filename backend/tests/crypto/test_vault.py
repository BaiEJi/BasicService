"""加密保险库 API 测试。

覆盖记录创建、读取、复制、更新、删除，以及用户隔离和 token 轮换后的解密能力。
"""

import pytest

from app.modules.crypto.models import CryptoVaultRecord
from app.modules.crypto.services import decrypt_record


def _auth(token: str) -> dict:
    """构造 Bearer 认证头。"""
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def vault_record(client, user_token, normal_user, db_session):
    """创建一个普通用户的保险库记录。"""
    resp = await client.post(
        "/api/crypto/v1/vault/records",
        json={
            "name": "测试密钥",
            "category": "api_key",
            "plaintext": "secret-api-key-12345",
        },
        headers=_auth(user_token),
    )
    assert resp.status_code == 201, resp.text
    record = resp.json()

    # 把用户模型的改动（crypto_dek / crypto_salt）刷回数据库
    await db_session.refresh(normal_user)
    return record


async def test_create_vault_record(client, user_token):
    """创建记录后应返回不含明文的元数据。"""
    resp = await client.post(
        "/api/crypto/v1/vault/records",
        json={
            "name": "GitHub Token",
            "category": "api_key",
            "plaintext": "ghp_super_secret",
        },
        headers=_auth(user_token),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "GitHub Token"
    assert data["category"] == "api_key"
    assert "plaintext" not in data
    assert "ciphertext" not in data
    assert "user_id" in data


async def test_list_vault_records(client, user_token, vault_record):
    """列表接口只返回当前用户的记录元数据。"""
    resp = await client.get(
        "/api/crypto/v1/vault/records", headers=_auth(user_token)
    )
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["name"] == "测试密钥"
    assert "plaintext" not in items[0]


async def test_get_vault_record_metadata(client, user_token, vault_record):
    """单条详情只返回元数据，不含明文。"""
    resp = await client.get(
        f"/api/crypto/v1/vault/records/{vault_record['id']}",
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "测试密钥"
    assert "plaintext" not in data
    assert "ciphertext" not in data


async def test_copy_vault_record(client, user_token, vault_record):
    """复制接口返回正确的明文。"""
    resp = await client.post(
        f"/api/crypto/v1/vault/records/{vault_record['id']}/copy",
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    assert resp.json()["plaintext"] == "secret-api-key-12345"


async def test_update_vault_record(client, user_token, vault_record, normal_user):
    """更新明文后应能解密出新内容。"""
    resp = await client.put(
        f"/api/crypto/v1/vault/records/{vault_record['id']}",
        json={"plaintext": "updated-secret"},
        headers=_auth(user_token),
    )
    assert resp.status_code == 200

    resp = await client.post(
        f"/api/crypto/v1/vault/records/{vault_record['id']}/copy",
        headers=_auth(user_token),
    )
    assert resp.json()["plaintext"] == "updated-secret"



async def test_delete_vault_record(client, user_token, vault_record):
    """删除后记录应不存在。"""
    resp = await client.delete(
        f"/api/crypto/v1/vault/records/{vault_record['id']}",
        headers=_auth(user_token),
    )
    assert resp.status_code == 204

    resp = await client.get(
        f"/api/crypto/v1/vault/records/{vault_record['id']}",
        headers=_auth(user_token),
    )
    assert resp.status_code == 404


async def test_user_cannot_access_others_record(
    client, user_token, admin_token, vault_record
):
    """普通用户不能访问其他用户的保险库记录。"""
    resp = await client.get(
        f"/api/crypto/v1/vault/records/{vault_record['id']}",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 403


async def test_token_regeneration_preserves_vault(
    client, admin_token, admin_user, db_session
):
    """管理员重新生成自己的 token 后，历史保险库记录仍可解密。"""
    # 1. 创建一条记录
    resp = await client.post(
        "/api/crypto/v1/vault/records",
        json={"name": "admin secret", "category": "password", "plaintext": "admin-pwd"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201
    record_id = resp.json()["id"]

    # 2. 重新生成 admin 自己的 token
    resp = await client.post(
        f"/api/system/v1/users/{admin_user.id}/regenerate-token",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    new_token = resp.json()["api_token"]

    # 3. 用新 token 登录获取 JWT
    resp = await client.post(
        "/token",
        data={"username": admin_user.username, "password": "admin123"},
    )
    assert resp.status_code == 200
    new_admin_token = resp.json()["access_token"]

    # 4. 用新 token 复制记录，应仍能解密
    resp = await client.post(
        f"/api/crypto/v1/vault/records/{record_id}/copy",
        headers=_auth(new_admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["plaintext"] == "admin-pwd"
