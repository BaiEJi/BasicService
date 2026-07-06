"""加密工具箱 API 测试。

覆盖 Fernet 加解密、SHA-256 哈希、HMAC 签名验签和随机生成。
"""

import pytest

from basic_tool.crypto import generate_fernet_key


def _auth(token: str) -> dict:
    """构造 Bearer 认证头。"""
    return {"Authorization": f"Bearer {token}"}


async def test_encrypt_decrypt_roundtrip(client, user_token):
    """Fernet 加解密应可逆。"""
    key = generate_fernet_key()
    plaintext = "hello crypto"

    resp = await client.post(
        "/api/crypto/v1/tools/encrypt",
        json={"plaintext": plaintext, "key": key},
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    ciphertext = resp.json()["ciphertext"]
    assert ciphertext != plaintext

    resp = await client.post(
        "/api/crypto/v1/tools/decrypt",
        json={"ciphertext": ciphertext, "key": key},
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    assert resp.json()["plaintext"] == plaintext


async def test_decrypt_with_wrong_key_fails(client, user_token):
    """用错误密钥解密应返回 400。"""
    key = generate_fernet_key()
    resp = await client.post(
        "/api/crypto/v1/tools/encrypt",
        json={"plaintext": "secret", "key": key},
        headers=_auth(user_token),
    )
    ciphertext = resp.json()["ciphertext"]

    wrong_key = generate_fernet_key()
    resp = await client.post(
        "/api/crypto/v1/tools/decrypt",
        json={"ciphertext": ciphertext, "key": wrong_key},
        headers=_auth(user_token),
    )
    assert resp.status_code == 400


async def test_hash_sha256(client, user_token):
    """SHA-256 哈希结果长度为 64。"""
    resp = await client.post(
        "/api/crypto/v1/tools/hash",
        json={"data": "hello"},
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    assert len(resp.json()["hash"]) == 64


async def test_sign_verify(client, user_token):
    """HMAC 签名验签应匹配。"""
    resp = await client.post(
        "/api/crypto/v1/tools/sign",
        json={"data": "hello", "key": "my-key"},
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    signature = resp.json()["signature"]

    resp = await client.post(
        "/api/crypto/v1/tools/verify",
        json={"data": "hello", "key": "my-key", "signature": signature},
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    assert resp.json()["valid"] is True


async def test_verify_with_wrong_signature(client, user_token):
    """HMAC 验签应能识别错误签名。"""
    resp = await client.post(
        "/api/crypto/v1/tools/verify",
        json={"data": "hello", "key": "my-key", "signature": "a" * 64},
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    assert resp.json()["valid"] is False


async def test_generate_key(client, user_token):
    """生成的密钥应为合法 Fernet 密钥格式。"""
    resp = await client.post(
        "/api/crypto/v1/tools/generate-key",
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    key = resp.json()["key"]
    assert len(key) == 44  # 32 字节 base64 url-safe 编码长度


@pytest.mark.parametrize("hex_format,expected_len", [(False, 43), (True, 64)])
async def test_generate_token(client, user_token, hex_format, expected_len):
    """生成默认长度的随机 token。"""
    resp = await client.post(
        "/api/crypto/v1/tools/generate-token",
        json={"hex": hex_format},
        headers=_auth(user_token),
    )
    assert resp.status_code == 200
    token = resp.json()["token"]
    assert len(token) == expected_len
