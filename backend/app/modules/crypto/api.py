"""加密工具 API 路由。

提供两部分能力：
- 保险库：用户加密存储敏感数据，支持 CRUD 和复制明文。
- 工具箱：通用密码学操作（Fernet 加解密、SHA-256、HMAC、随机生成）。

所有密码学底层能力均委托给 basic_tool.crypto SDK。
"""

from fastapi import APIRouter, Depends
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user
from app.modules.crypto.models import CryptoVaultRecord
from app.modules.crypto.schemas import (
    CryptoToolDecryptRequest,
    CryptoToolDecryptResponse,
    CryptoToolEncryptRequest,
    CryptoToolEncryptResponse,
    CryptoToolGenerateKeyResponse,
    CryptoToolGenerateTokenRequest,
    CryptoToolGenerateTokenResponse,
    CryptoToolHashRequest,
    CryptoToolHashResponse,
    CryptoToolSignRequest,
    CryptoToolSignResponse,
    CryptoToolVerifyRequest,
    CryptoToolVerifyResponse,
    CryptoVaultRecordCopyResponse,
    CryptoVaultRecordCreate,
    CryptoVaultRecordResponse,
    CryptoVaultRecordUpdate,
)
from app.modules.crypto.services import (
    decrypt_record,
    encrypt_record,
    tool_generate_token,
    tool_hash,
    tool_sign,
    tool_verify,
)
from app.modules.user.models import User
from basic_tool.crypto import decrypt_str, encrypt_str, generate_fernet_key
from basic_tool.crypto.config import CryptoConfig
from basic_tool.errors.codes import CommonErrors

vault_router = APIRouter(prefix="/api/crypto/v1/vault", tags=["crypto-vault"])
tools_router = APIRouter(prefix="/api/crypto/v1/tools", tags=["crypto-tools"])


# ============================================================
# 保险库
# ============================================================


@vault_router.get("/records", response_model=list[CryptoVaultRecordResponse])
async def list_vault_records(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CryptoVaultRecord]:
    """获取当前用户的保险库记录列表（不含明文）。

    Args:
        current_user: 当前已认证用户。
        db: 数据库会话。

    Returns:
        按创建时间倒序排列的记录列表。
    """
    result = await db.execute(
        select(CryptoVaultRecord)
        .where(CryptoVaultRecord.user_id == current_user.id)
        .order_by(CryptoVaultRecord.id.desc())
    )
    return list(result.scalars().all())


@vault_router.post("/records", response_model=CryptoVaultRecordResponse, status_code=201)
async def create_vault_record(
    data: CryptoVaultRecordCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CryptoVaultRecord:
    """创建加密保险库记录。

    Args:
        data: 记录创建请求（名称、分类、明文）。
        current_user: 当前已认证用户。
        db: 数据库会话。

    Returns:
        新创建的记录（不含明文）。
    """
    # 使用 db 会话中的用户对象，确保 crypto_dek / crypto_salt 的修改能被提交。
    result = await db.execute(select(User).where(User.id == current_user.id))
    db_user = result.scalar_one()

    ciphertext = encrypt_record(db_user, data.plaintext)
    record = CryptoVaultRecord(
        user_id=current_user.id,
        name=data.name,
        category=data.category,
        ciphertext=ciphertext,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    logger.info("创建保险库记录", user_id=current_user.id, record_id=record.id)
    return record


@vault_router.get("/records/{record_id}", response_model=CryptoVaultRecordResponse)
async def get_vault_record(
    record_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CryptoVaultRecord:
    """获取单条保险库记录元数据（不含明文）。

    Args:
        record_id: 记录 ID。
        current_user: 当前已认证用户。
        db: 数据库会话。

    Returns:
        记录元数据。

    Raises:
        AppError(404): 记录不存在。
        AppError(403): 记录不属于当前用户。
    """
    record = await _get_owned_record(record_id, current_user, db)
    return record


@vault_router.post(
    "/records/{record_id}/copy", response_model=CryptoVaultRecordCopyResponse
)
async def copy_vault_record(
    record_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CryptoVaultRecordCopyResponse:
    """复制保险库记录明文到剪贴板。

    解密记录明文并返回，前端应立即写入剪贴板，不在页面上展示。

    Args:
        record_id: 记录 ID。
        current_user: 当前已认证用户。
        db: 数据库会话。

    Returns:
        包含明文的响应对象。

    Raises:
        AppError(404): 记录不存在。
        AppError(403): 记录不属于当前用户。
    """
    record = await _get_owned_record(record_id, current_user, db)
    plaintext = decrypt_record(current_user, record.ciphertext)
    logger.info("复制保险库记录", user_id=current_user.id, record_id=record.id)
    return CryptoVaultRecordCopyResponse(plaintext=plaintext)


@vault_router.put("/records/{record_id}", response_model=CryptoVaultRecordResponse)
async def update_vault_record(
    record_id: int,
    data: CryptoVaultRecordUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CryptoVaultRecord:
    """更新保险库记录。

    仅更新提供的非 None 字段。如果提供 plaintext，会重新加密 ciphertext。

    Args:
        record_id: 记录 ID。
        data: 待更新字段。
        current_user: 当前已认证用户。
        db: 数据库会话。

    Returns:
        更新后的记录（不含明文）。

    Raises:
        AppError(404): 记录不存在。
        AppError(403): 记录不属于当前用户。
    """
    record = await _get_owned_record(record_id, current_user, db)

    if data.name is not None:
        record.name = data.name
    if data.category is not None:
        record.category = data.category
    if data.plaintext is not None:
        result = await db.execute(select(User).where(User.id == current_user.id))
        db_user = result.scalar_one()
        record.ciphertext = encrypt_record(db_user, data.plaintext)

    await db.commit()
    await db.refresh(record)
    logger.info("更新保险库记录", user_id=current_user.id, record_id=record.id)
    return record


@vault_router.delete("/records/{record_id}", status_code=204)
async def delete_vault_record(
    record_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """删除保险库记录。

    Args:
        record_id: 记录 ID。
        current_user: 当前已认证用户。
        db: 数据库会话。

    Raises:
        AppError(404): 记录不存在。
        AppError(403): 记录不属于当前用户。
    """
    record = await _get_owned_record(record_id, current_user, db)
    await db.delete(record)
    await db.commit()
    logger.info("删除保险库记录", user_id=current_user.id, record_id=record.id)


async def _get_owned_record(
    record_id: int, current_user: User, db: AsyncSession
) -> CryptoVaultRecord:
    """获取记录并校验所有权。

    Args:
        record_id: 记录 ID。
        current_user: 当前已认证用户。
        db: 数据库会话。

    Returns:
        记录对象。

    Raises:
        AppError(404): 记录不存在。
        AppError(403): 记录不属于当前用户。
    """
    result = await db.execute(
        select(CryptoVaultRecord).where(CryptoVaultRecord.id == record_id)
    )
    record = result.scalar_one_or_none()
    if record is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="CryptoVaultRecord", resource_id=record_id
        )
    if record.user_id != current_user.id:
        raise CommonErrors.ACCESS_FORBIDDEN(resource="CryptoVaultRecord")
    return record


# ============================================================
# 工具箱
# ============================================================


@tools_router.post("/encrypt", response_model=CryptoToolEncryptResponse)
async def tool_encrypt(data: CryptoToolEncryptRequest) -> CryptoToolEncryptResponse:
    """使用用户提供的 Fernet 密钥加密明文。

    Args:
        data: 明文和 Fernet 密钥。

    Returns:
        base64 编码的密文。
    """
    config = CryptoConfig(fernet_key=data.key)
    ciphertext = encrypt_str(data.plaintext, config).decode("ascii")
    return CryptoToolEncryptResponse(ciphertext=ciphertext)


@tools_router.post("/decrypt", response_model=CryptoToolDecryptResponse)
async def tool_decrypt(data: CryptoToolDecryptRequest) -> CryptoToolDecryptResponse:
    """使用用户提供的 Fernet 密钥解密密文。

    Args:
        data: 密文和 Fernet 密钥。

    Returns:
        解密后的明文。
    """
    config = CryptoConfig(fernet_key=data.key)
    plaintext = decrypt_str(data.ciphertext.encode("ascii"), config)
    return CryptoToolDecryptResponse(plaintext=plaintext)


@tools_router.post("/hash", response_model=CryptoToolHashResponse)
async def tool_hash_endpoint(data: CryptoToolHashRequest) -> CryptoToolHashResponse:
    """计算 SHA-256 哈希。

    Args:
        data: 待哈希字符串。

    Returns:
        64 字符十六进制哈希值。
    """
    return CryptoToolHashResponse(hash=tool_hash(data.data))


@tools_router.post("/sign", response_model=CryptoToolSignResponse)
async def tool_sign_endpoint(data: CryptoToolSignRequest) -> CryptoToolSignResponse:
    """计算 HMAC-SHA256 签名。

    Args:
        data: 数据和密钥。

    Returns:
        64 字符十六进制签名值。
    """
    return CryptoToolSignResponse(signature=tool_sign(data.data, data.key))


@tools_router.post("/verify", response_model=CryptoToolVerifyResponse)
async def tool_verify_endpoint(
    data: CryptoToolVerifyRequest,
) -> CryptoToolVerifyResponse:
    """验证 HMAC-SHA256 签名。

    Args:
        data: 数据、密钥和签名。

    Returns:
        签名是否有效。
    """
    return CryptoToolVerifyResponse(valid=tool_verify(data.data, data.key, data.signature))


@tools_router.post("/generate-key", response_model=CryptoToolGenerateKeyResponse)
async def tool_generate_key() -> CryptoToolGenerateKeyResponse:
    """生成一个新的 Fernet 密钥。

    Returns:
        base64 url-safe 编码的 32 字节密钥。
    """
    return CryptoToolGenerateKeyResponse(key=generate_fernet_key())


@tools_router.post("/generate-token", response_model=CryptoToolGenerateTokenResponse)
async def tool_generate_token_endpoint(
    data: CryptoToolGenerateTokenRequest,
) -> CryptoToolGenerateTokenResponse:
    """生成随机 Token。

    Args:
        data: Token 长度与格式选项。

    Returns:
        随机 Token 字符串。
    """
    token = tool_generate_token(length=data.length, hex_format=data.hex)
    return CryptoToolGenerateTokenResponse(token=token)
