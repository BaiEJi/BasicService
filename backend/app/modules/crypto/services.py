"""加密工具业务逻辑。

提供用户 DEK 管理、保险库记录加解密，以及工具箱所需的通用密码学操作。
所有底层密码学能力均来自 basic_tool.crypto SDK。
"""

import base64
import secrets

from cryptography.fernet import Fernet

from app.config import settings
from app.modules.user.models import User
from basic_tool.crypto import (
    decrypt_str,
    derive_key_hkdf,
    encrypt_str,
    generate_fernet_key,
    generate_hex_token,
    generate_token,
    sha256_hex,
    sign,
    verify,
)


# ============================================================
# 用户 DEK / KEK 管理
# ============================================================


def derive_kek(api_token: str, salt: str) -> str:
    """从用户 api_token 和主密钥派生 KEK。

    使用 HKDF-SHA256，输出 32 字节原始密钥后再 base64 url-safe 编码，
    使其可以直接作为 Fernet 密钥使用。

    Args:
        api_token: 用户的 API token。
        salt: 用户的固定盐值。

    Returns:
        base64 url-safe 编码的 32 字节 KEK 字符串。
    """
    raw_key = derive_key_hkdf(
        master_key=(api_token + settings.crypto_master_secret).encode("utf-8"),
        salt=salt.encode("utf-8"),
        info=b"crypto-vault-kek",
        length=32,
    )
    return base64.urlsafe_b64encode(raw_key).decode("ascii")


def _ensure_user_dek(user: User) -> str:
    """确保用户已存在 DEK，没有则生成并保存。

    DEK（数据加密密钥）是长期不变的随机 Fernet 密钥，
    本身用 KEK 加密后存储在 users.crypto_dek 中。

    Args:
        user: 当前用户模型对象。

    Returns:
        用户的明文 DEK。
    """
    if user.crypto_dek and user.crypto_salt:
        kek = derive_kek(user.api_token, user.crypto_salt)
        return Fernet(kek).decrypt(user.crypto_dek.encode("ascii")).decode("ascii")

    dek = generate_fernet_key()
    salt = secrets.token_hex(16)
    kek = derive_kek(user.api_token, salt)
    encrypted_dek = Fernet(kek).encrypt(dek.encode("ascii"))
    user.crypto_dek = encrypted_dek.decode("ascii")
    user.crypto_salt = salt
    return dek


def _decrypt_user_dek(user: User) -> str:
    """解密出用户的 DEK。

    Args:
        user: 当前用户模型对象。

    Returns:
        用户的明文 DEK。

    Raises:
        ValueError: 用户尚未初始化 DEK。
    """
    if not user.crypto_dek or not user.crypto_salt:
        raise ValueError("user DEK not initialized")
    kek = derive_kek(user.api_token, user.crypto_salt)
    return Fernet(kek).decrypt(user.crypto_dek.encode("ascii")).decode("ascii")


def migrate_user_dek(user: User, old_api_token: str) -> None:
    """用户 api_token 轮换后，用旧 token 解出 DEK 再用新 token 重加密。

    这是解决 api_token 可变问题的关键：DEK 本身不变，只更换外层 KEK。

    Args:
        user: 当前用户模型对象（api_token 已经是新值）。
        old_api_token: 轮换前的旧 API token。
    """
    if not user.crypto_dek or not user.crypto_salt:
        return

    old_kek = derive_kek(old_api_token, user.crypto_salt)
    dek = Fernet(old_kek).decrypt(user.crypto_dek.encode("ascii")).decode("ascii")

    new_kek = derive_kek(user.api_token, user.crypto_salt)
    user.crypto_dek = Fernet(new_kek).encrypt(dek.encode("ascii")).decode("ascii")


# ============================================================
# 保险库记录加解密
# ============================================================


def encrypt_record(user: User, plaintext: str) -> str:
    """用用户 DEK 加密明文。

    Args:
        user: 当前用户。
        plaintext: 待加密的明文。

    Returns:
        base64 编码的 Fernet 密文。
    """
    dek = _ensure_user_dek(user)
    return encrypt_str(plaintext, _fernet_config(dek)).decode("ascii")


def decrypt_record(user: User, ciphertext: str) -> str:
    """用用户 DEK 解密密文。

    Args:
        user: 当前用户。
        ciphertext: base64 编码的 Fernet 密文。

    Returns:
        解密后的明文。
    """
    dek = _decrypt_user_dek(user)
    return decrypt_str(ciphertext.encode("ascii"), _fernet_config(dek))


def _fernet_config(key: str):
    """构造一个只包含 fernet_key 的 CryptoConfig 对象。

    Args:
        key: Fernet 密钥字符串。

    Returns:
        basic_tool.crypto.CryptoConfig 实例。
    """
    from basic_tool.crypto.config import CryptoConfig

    return CryptoConfig(fernet_key=key)


# ============================================================
# 工具箱通用操作
# ============================================================


def tool_hash(data: str) -> str:
    """计算字符串的 SHA-256 哈希。

    Args:
        data: 待哈希字符串。

    Returns:
        64 字符十六进制哈希值。
    """
    return sha256_hex(data.encode("utf-8"))


def tool_sign(data: str, key: str) -> str:
    """使用 HMAC-SHA256 对数据签名。

    Args:
        data: 待签名数据。
        key: 签名密钥字符串。

    Returns:
        64 字符十六进制签名值。
    """
    return sign(data.encode("utf-8"), key.encode("utf-8"))


def tool_verify(data: str, key: str, signature: str) -> bool:
    """验证 HMAC-SHA256 签名。

    Args:
        data: 原始数据。
        key: 签名密钥字符串。
        signature: 待验证的十六进制签名。

    Returns:
        签名是否有效。
    """
    return verify(data.encode("utf-8"), key.encode("utf-8"), signature)


def tool_generate_token(length: int | None = None, hex_format: bool = False) -> str:
    """生成随机 Token。

    Args:
        length: Token 字节长度，None 时使用 SDK 默认 32 字节。
        hex_format: 是否输出十六进制格式。

    Returns:
        随机 Token 字符串。
    """
    if hex_format:
        return generate_hex_token(length)
    return generate_token(length)
