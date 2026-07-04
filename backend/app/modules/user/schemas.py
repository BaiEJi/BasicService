"""用户管理 Pydantic Schema。

定义请求和响应的数据模型，用于 API 接口的数据验证和序列化。
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserResponse(BaseModel):
    """用户响应模型（不含密码哈希）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    api_token: str
    role: str
    status: str
    email: str | None = None
    phone: str | None = None
    avatar: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class UserCreate(BaseModel):
    """创建用户请求。"""

    username: str
    password: str
    role: str = "user"
    status: str = "active"
    email: str | None = None
    phone: str | None = None
    avatar: str | None = None


class UserUpdate(BaseModel):
    """更新用户请求（全部可选）。"""

    password: str | None = None
    role: str | None = None
    status: str | None = None
    email: str | None = None
    phone: str | None = None
    avatar: str | None = None


class UserMe(BaseModel):
    """当前用户信息（/me 端点）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    api_token: str
    role: str
    status: str
    email: str | None = None
    phone: str | None = None
    avatar: str | None = None
