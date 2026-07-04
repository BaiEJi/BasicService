"""KV存储 Pydantic schemas。

定义 Space 和 KV（键值）CRUD 操作的请求/响应模型，包含批量导入 payload。
响应模型通过 ``ConfigDict(from_attributes=True)`` 支持 ORM 转换。
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class SpaceCreate(BaseModel):
    name: str
    description: str | None = None
    visibility: Literal["private", "public"] = "private"
    rate_limit: int = 100


class SpaceUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    visibility: Literal["private", "public"] | None = None
    rate_limit: int | None = None


class SpaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    description: str | None
    visibility: str
    rate_limit: int
    created_at: datetime
    updated_at: datetime


class KvCreate(BaseModel):
    key: str
    value: str
    description: str | None = None
    value_type: Literal["string", "json"] = "string"


class KvUpdate(BaseModel):
    value: str
    description: str | None = None
    value_type: Literal["string", "json"] = "string"


class KvResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    space_id: int
    key: str
    value: str
    description: str | None
    value_type: str
    created_at: datetime
    updated_at: datetime


class KvImportItem(BaseModel):
    key: str
    value: str
    description: str | None = None
    value_type: Literal["string", "json"] = "string"


class KvImportRequest(BaseModel):
    """KV 条目批量导入请求。

    Attributes:
        keys: 要导入的条目列表。
        strategy: 冲突解决策略 — ``"skip"``（默认，跳过已存在的）或 ``"overwrite"``（覆盖）。
    """

    keys: list[KvImportItem]
    strategy: Literal["overwrite", "skip"] = "skip"
