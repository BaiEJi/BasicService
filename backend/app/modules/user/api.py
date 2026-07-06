"""用户管理 API 路由。

提供用户管理的完整 CRUD 端点，包括：
- /me: 获取当前用户信息（任何已登录用户）
- 列表（仅 admin）
- 创建（仅 admin，密码用 hash_password）
- 获取指定用户（仅 admin）
- 更新（仅 admin）
- 删除（仅 admin，应用层级联删除用户的 spaces + KV + 清理缓存，禁止删除自己）
"""

from fastapi import APIRouter, Depends, Query, Request
from loguru import logger
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user, require_admin
from app.modules.kvstore.models import KvEntry, Space
from app.modules.kvstore.services import invalidate_space_cache
from app.modules.crypto.services import migrate_user_dek
from app.modules.user.models import User, _generate_token
from app.modules.user.schemas import UserCreate, UserMe, UserResponse, UserUpdate
from basic_tool.crypto.password import hash_password
from basic_tool.errors.codes import CommonErrors

users_router = APIRouter(prefix="/api/system/v1/users", tags=["system-users"])


@users_router.get("/me", response_model=UserMe)
async def get_me(current_user: User = Depends(get_current_user)) -> User:
    """获取当前登录用户的信息。

    Args:
        current_user: 由 get_current_user 注入的当前已认证用户。

    Returns:
        当前用户信息（UserMe，不含 password_hash）。
    """
    return current_user


@users_router.get("", response_model=list[UserResponse])
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[User]:
    """获取用户列表（仅 admin）。

    Args:
        page: 页码（从 1 开始）。
        page_size: 每页数量（1-100）。
        admin: 由 require_admin 注入的管理员（仅用于权限校验）。
        db: 异步数据库会话。

    Returns:
        按 id 升序排列的用户列表（UserResponse，不含 password_hash）。

    Raises:
        AppError(403): 非管理员。
    """
    result = await db.execute(
        select(User)
        .order_by(User.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return result.scalars().all()


@users_router.post("", response_model=UserResponse, status_code=201)
async def create_user(
    data: UserCreate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    """创建用户（仅 admin）。

    密码通过 SDK hash_password 加密（Argon2id）。

    Args:
        data: 用户创建参数（username、password、role、status、email、phone、avatar）。
        admin: 由 require_admin 注入的管理员（仅用于权限校验）。
        db: 异步数据库会话。

    Returns:
        新创建的用户（UserResponse，不含 password_hash）。

    Raises:
        AppError(403): 非管理员。
        AppError(409): 用户名已存在。
    """
    existing = await db.execute(select(User).where(User.username == data.username))
    if existing.scalar_one_or_none() is not None:
        raise CommonErrors.RESOURCE_ALREADY_EXISTS(
            resource="User", resource_id=data.username
        )

    user = User(
        username=data.username,
        password_hash=hash_password(data.password),
        role=data.role,
        status=data.status,
        email=data.email,
        phone=data.phone,
        avatar=data.avatar,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    logger.info(
        "创建用户",
        operator_id=admin.id,
        new_user_id=user.id,
        username=data.username,
        role=data.role,
    )
    return user


@users_router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    """获取指定用户详情（仅 admin）。

    Args:
        user_id: 目标用户 ID。
        admin: 由 require_admin 注入的管理员（仅用于权限校验）。
        db: 异步数据库会话。

    Returns:
        目标用户信息（UserResponse，不含 password_hash）。

    Raises:
        AppError(403): 非管理员。
        AppError(404): 目标用户不存在。
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="User", resource_id=user_id)
    return user


@users_router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    data: UserUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    """更新用户（仅 admin）。

    仅提供的非 None 字段会被写入。

    Args:
        user_id: 目标用户 ID。
        data: 待更新字段。
        admin: 由 require_admin 注入的管理员（仅用于权限校验）。
        db: 异步数据库会话。

    Returns:
        更新后的用户（UserResponse，不含 password_hash）。

    Raises:
        AppError(403): 非管理员。
        AppError(404): 目标用户不存在。
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="User", resource_id=user_id)

    # 管理员账号不允许被禁用
    if user.role == "admin" and data.status == "disabled":
        raise CommonErrors.PARAM_INVALID(
            param="status", reason="管理员账号不允许被禁用"
        )

    if data.password is not None:
        user.password_hash = hash_password(data.password)
    if data.role is not None:
        user.role = data.role
    if data.status is not None:
        user.status = data.status
    if data.email is not None:
        user.email = data.email
    if data.phone is not None:
        user.phone = data.phone
    if data.avatar is not None:
        user.avatar = data.avatar
    await db.commit()
    await db.refresh(user)
    logger.info("更新用户", operator_id=admin.id, target_user_id=user_id)
    return user


@users_router.delete("/{user_id}", status_code=204)
async def delete_user(
    user_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> None:
    """删除用户（仅 admin）。

    应用层级联删除：
        1. 查询该用户的所有 Space。
        2. 删除这些 Space 下的所有 KV。
        3. 删除这些 Space 本身。
        4. 删除用户。
        5. 清理这些 Space 对应的 Redis 缓存。

    不允许删除自己（避免误操作锁死系统）。

    Args:
        user_id: 目标用户 ID。
        request: FastAPI 请求对象，用于访问 app.state.cache。
        admin: 由 require_admin 注入的管理员。
        db: 异步数据库会话。

    Raises:
        AppError(400): 尝试删除自己。
        AppError(403): 非管理员。
        AppError(404): 目标用户不存在。
    """
    if admin.id == user_id:
        raise CommonErrors.PARAM_INVALID(
            param="user_id", reason="不能删除当前登录的管理员账号"
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="User", resource_id=user_id)

    spaces_result = await db.execute(select(Space).where(Space.user_id == user_id))
    spaces = spaces_result.scalars().all()
    space_ids = [s.id for s in spaces]

    if space_ids:
        await db.execute(delete(KvEntry).where(KvEntry.space_id.in_(space_ids)))
        await db.execute(delete(Space).where(Space.id.in_(space_ids)))

    await db.delete(user)
    await db.commit()

    cache = request.app.state.cache
    for sid in space_ids:
        await invalidate_space_cache(cache, sid)

    logger.info(
        "删除用户",
        operator_id=admin.id,
        deleted_user_id=user_id,
        deleted_space_count=len(space_ids),
    )


@users_router.post("/{user_id}/regenerate-token", response_model=UserResponse)
async def regenerate_token(
    user_id: int,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    """重新生成用户的 API Token（仅 admin）。

    Args:
        user_id: 目标用户 ID。
        admin: 由 require_admin 注入的管理员。
        db: 异步数据库会话。

    Returns:
        更新后的用户（含新 api_token）。

    Raises:
        AppError(404): 目标用户不存在。
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="User", resource_id=user_id)

    old_api_token = user.api_token
    user.api_token = _generate_token()

    # 如果用户已初始化加密保险库 DEK，需要用旧 token 解出后
    # 再用新 token 重新加密，避免 token 轮换后保险库数据无法解密。
    migrate_user_dek(user, old_api_token)

    await db.commit()
    await db.refresh(user)
    logger.info("重新生成 API Token", operator_id=admin.id, target_user_id=user_id)
    return user
