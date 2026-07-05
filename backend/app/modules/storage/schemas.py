"""Storage Pydantic schemas。

请求/响应模型，与前端类型定义对齐。
响应不带 ApiResponse 包装层，直接返回业务对象。
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FileResponse(BaseModel):
    """文件响应模型。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    storage_key: str
    filename: str
    content_type: str | None = None
    size: int
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class FileUpdate(BaseModel):
    """文件更新请求（重命名 / 改描述）。

    重命名时校验同一用户下 filename 唯一。
    """

    filename: str | None = None
    description: str | None = None


class FileListResponse(BaseModel):
    """文件列表响应（分页）。"""

    items: list[FileResponse]
    total: int


class QuotaResponse(BaseModel):
    """当前用户配额用量。"""

    used: int
    limit: int
    file_count: int
