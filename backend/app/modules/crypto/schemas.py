"""加密工具 Pydantic Schema。

定义保险库和工具箱 API 的请求/响应模型。
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# 保险库
# ============================================================


class CryptoVaultRecordCreate(BaseModel):
    """创建保险库记录请求。"""

    name: str = Field(..., min_length=1, max_length=128)
    category: str = Field(..., min_length=1, max_length=32)
    plaintext: str = Field(..., min_length=1, max_length=2048)


class CryptoVaultRecordUpdate(BaseModel):
    """更新保险库记录请求（全部可选）。"""

    name: str | None = Field(default=None, min_length=1, max_length=128)
    category: str | None = Field(default=None, min_length=1, max_length=32)
    plaintext: str | None = Field(default=None, min_length=1, max_length=2048)


class CryptoVaultRecordResponse(BaseModel):
    """保险库记录响应（不含明文）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    category: str
    created_at: datetime
    updated_at: datetime | None = None


class CryptoVaultRecordCopyResponse(BaseModel):
    """复制保险库记录明文响应。"""

    plaintext: str


# ============================================================
# 工具箱
# ============================================================


class CryptoToolEncryptRequest(BaseModel):
    """Fernet 加密请求。"""

    plaintext: str
    key: str


class CryptoToolEncryptResponse(BaseModel):
    """Fernet 加密响应。"""

    ciphertext: str


class CryptoToolDecryptRequest(BaseModel):
    """Fernet 解密请求。"""

    ciphertext: str
    key: str


class CryptoToolDecryptResponse(BaseModel):
    """Fernet 解密响应。"""

    plaintext: str


class CryptoToolHashRequest(BaseModel):
    """SHA-256 哈希请求。"""

    data: str


class CryptoToolHashResponse(BaseModel):
    """SHA-256 哈希响应。"""

    hash: str


class CryptoToolSignRequest(BaseModel):
    """HMAC 签名请求。"""

    data: str
    key: str


class CryptoToolSignResponse(BaseModel):
    """HMAC 签名响应。"""

    signature: str


class CryptoToolVerifyRequest(BaseModel):
    """HMAC 验签请求。"""

    data: str
    key: str
    signature: str


class CryptoToolVerifyResponse(BaseModel):
    """HMAC 验签响应。"""

    valid: bool


class CryptoToolGenerateKeyResponse(BaseModel):
    """生成 Fernet 密钥响应。"""

    key: str


class CryptoToolGenerateTokenRequest(BaseModel):
    """生成随机 Token 请求。"""

    length: int | None = Field(default=None, ge=1, le=128)
    hex: bool = False


class CryptoToolGenerateTokenResponse(BaseModel):
    """生成随机 Token 响应。"""

    token: str
