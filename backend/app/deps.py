"""认证与权限依赖注入。

提供 FastAPI 依赖函数，用于从 JWT 中提取当前用户、校验管理员权限、
校验 Space 访问权限、检查 KV 配额，以及 OpenAPI token 鉴权。

设计说明：
    get_current_user 通过 request.app.state.jwt_auth 复用 SDK 的 JWT
    解码与用户加载逻辑，避免循环导入（deps.py 不在模块级别导入
    main.py，而是在请求时从 app.state 获取 jwt_auth 实例）。

    kvstore 模型（Space/KvEntry）和 User 模型采用函数内惰性导入或
    TYPE_CHECKING，避免 deps.py ↔ app.modules.user / app.modules.kvstore
    之间的循环导入。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from basic_tool.errors import AppError
from basic_tool.errors.codes import CommonErrors

if TYPE_CHECKING:
    from app.modules.kvstore.models import KvEntry, Space
    from app.modules.user.models import User

# Token 提取器：从 Authorization: Bearer 头提取 token。
# auto_error=False 使得缺失 token 时返回 None 而非自动抛 401，
# 以便我们用统一的 AppError 格式响应。
_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/token", auto_error=False)


async def get_current_user(request: Request) -> User:
    """从 JWT 提取当前已认证用户。

    通过 app.state.jwt_auth（由 create_app 自动设置）复用 SDK 的
    JWT 解码与 user_loader 逻辑。

    Args:
        request: FastAPI 请求对象，用于获取 app.state.jwt_auth
                 和 Authorization 请求头。

    Returns:
        当前已认证的 User 对象。

    Raises:
        AppError(401): 缺少 token、token 无效或用户不存在。
    """
    jwt_auth = request.app.state.jwt_auth
    token = await _oauth2_scheme(request)
    if not token:
        raise CommonErrors.CREDENTIALS_ERROR()
    return await jwt_auth.get_current_user(token=token)


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """要求当前用户是管理员。

    Args:
        current_user: 已认证的当前用户（由 get_current_user 注入）。

    Returns:
        当前管理员用户。

    Raises:
        AppError(403): 当前用户不是管理员。
    """
    if current_user.role != "admin":
        raise CommonErrors.PERMISSION_DENIED(required_permission="admin")
    return current_user


def _check_space_access_core(space: Space, user: User) -> Space:
    """Space 访问权限的核心逻辑（供 JWT 和 token 两条路径复用）。

    权限规则：
        - owner / admin → 读写
        - public space → 只读
        - 其他 → 403
    """
    if space.user_id == user.id or user.role == "admin":
        return space
    if space.visibility == "public":
        return space
    raise CommonErrors.ACCESS_FORBIDDEN(resource="Space")


async def check_space_access(
    space_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Space:
    """校验当前用户对指定 Space 的访问权限（JWT 路径）。

    Args:
        space_id: 路径参数中的 Space ID。
        current_user: 已认证的当前用户。
        db: 异步数据库会话。

    Returns:
        目标 Space 对象。

    Raises:
        AppError(404): Space 不存在。
        AppError(403): 无访问权限。
    """
    from app.modules.kvstore.models import Space

    result = await db.execute(select(Space).where(Space.id == space_id))
    space = result.scalar_one_or_none()
    if space is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="Space", resource_id=space_id)
    return _check_space_access_core(space, current_user)


MAX_KV_PER_SPACE = 50


async def check_quota(space_id: int, db: AsyncSession) -> None:
    """检查指定 Space 下的 KV 数量是否达到上限（50）。

    每个 Space 最多 50 个 KV，全量返回由前端排序。

    Args:
        space_id: 目标 Space ID。
        db: 异步数据库会话。

    Raises:
        AppError(429): KV 数量已达上限。
    """
    from app.modules.kvstore.models import KvEntry

    result = await db.execute(
        select(func.count(KvEntry.id)).where(KvEntry.space_id == space_id)
    )
    count = result.scalar_one()
    if count >= MAX_KV_PER_SPACE:
        raise AppError(
            "QUOTA_EXCEEDED",
            f"Space KV 数量已达上限（{count}/{MAX_KV_PER_SPACE}）",
            429,
            context={"current": count, "limit": MAX_KV_PER_SPACE},
        )


# ====== OpenAPI token 鉴权 ======


async def get_user_from_api_token(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """通过 X-API-Token 请求头鉴权（OpenAPI 路径专用）。

    查找 api_token 对应的 active 用户。无需 JWT 登录流程，
    适用于外部系统集成场景。

    Args:
        request: FastAPI 请求对象。
        db: 异步数据库会话。

    Returns:
        通过 token 认证的用户。

    Raises:
        AppError(401): 缺少 token、token 无效或用户已禁用。
    """
    from app.modules.user.models import User

    token = request.headers.get("X-API-Token")
    if not token:
        raise CommonErrors.CREDENTIALS_ERROR()
    result = await db.execute(select(User).where(User.api_token == token))
    user = result.scalar_one_or_none()
    if user is None or user.status != "active":
        raise CommonErrors.CREDENTIALS_ERROR()
    return user


async def check_space_access_token(
    space_id: int,
    token_user: User = Depends(get_user_from_api_token),
    db: AsyncSession = Depends(get_db),
) -> tuple[Space, User]:
    """OpenAPI 路径的 Space 访问校验（token 鉴权）。

    与 check_space_access 逻辑一致，但用户来源不同。

    Returns:
        (Space 对象, token 用户) 元组。
    """
    from app.modules.kvstore.models import Space

    result = await db.execute(select(Space).where(Space.id == space_id))
    space = result.scalar_one_or_none()
    if space is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="Space", resource_id=space_id)
    _check_space_access_core(space, token_user)
    return space, token_user


# ====== Storage 文件访问与配额 ======


async def check_file_access(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> "File":
    """校验当前用户对指定文件的访问权限。

    权限规则：
        - owner（file.user_id == current_user.id）→ 全权限
        - admin → 全权限
        - 其他 → 403（文件全部私有，无 public 分享）

    Args:
        file_id: 路径参数中的 File ID。
        current_user: 已认证的当前用户。
        db: 异步数据库会话。

    Returns:
        目标 File 对象。

    Raises:
        AppError(404): 文件不存在。
        AppError(403): 无访问权限。
    """
    from app.modules.storage.models import File

    result = await db.execute(select(File).where(File.id == file_id))
    file = result.scalar_one_or_none()
    if file is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="File", resource_id=file_id)
    if file.user_id != current_user.id and current_user.role != "admin":
        raise CommonErrors.ACCESS_FORBIDDEN(resource="File")
    return file


async def check_file_quota(user_id: int, new_size: int, db: AsyncSession) -> None:
    """检查用户上传 new_size 字节后是否超出总配额。

    Args:
        user_id: 目标用户 ID。
        new_size: 待上传文件大小（字节）。
        db: 异步数据库会话。

    Raises:
        AppError(429): 配额超限，context 包含 used/limit/requested。
    """
    from app.modules.storage.models import File
    from app.config import settings

    result = await db.execute(
        select(func.coalesce(func.sum(File.size), 0)).where(File.user_id == user_id)
    )
    used = result.scalar_one()
    limit = settings.storage_user_quota
    if used + new_size > limit:
        raise AppError(
            "QUOTA_EXCEEDED",
            f"存储配额不足（已用 {used}，请求 {new_size}，上限 {limit}）",
            429,
            context={"used": used, "requested": new_size, "limit": limit},
        )
