"""KVStore API 路由。

合并 Spaces 和 Keys 的 CRUD 端点。

Spaces 功能：
    - 列表查询（普通用户看自己的 + public Space；admin 看所有）
    - 创建（当前用户为 owner，默认 visibility=private）
    - 详情查询（owner/admin/public 可读）
    - 更新（仅 owner/admin）
    - 删除（仅 owner/admin，应用层级联删除所有 KV + 清理缓存）

Keys 功能：
    - 列表 + 搜索（key ilike）+ 分页
    - 创建（先 check_quota，写 DB 后失效缓存）
    - 获取（cache-aside：先查缓存，未命中查 DB 后回填）
    - 更新（JSON 类型校验，写 DB 后失效缓存）
    - 删除（删 DB 后失效缓存）
    - 批量导入（overwrite/skip 策略）
    - 导出（返回 Space 所有 KV）
"""

import json

from fastapi import APIRouter, Depends, Query, Request
from loguru import logger
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import check_quota, check_space_access, get_current_user
from app.modules.kvstore.models import KvEntry, Space
from app.modules.kvstore.schemas import (
    KvCreate,
    KvImportRequest,
    KvResponse,
    KvUpdate,
    SpaceCreate,
    SpaceResponse,
    SpaceUpdate,
)
from app.modules.kvstore.services import (
    check_rate_limit,
    get_kv_cached,
    invalidate_kv_cache,
    invalidate_space_cache,
    set_kv_cache,
)
from basic_tool.errors import AppError
from basic_tool.errors.codes import CommonErrors


# ============================================================
# Spaces 路由
# ============================================================

spaces_router = APIRouter(prefix="/api/kvstore/v1/spaces", tags=["kvstore-spaces"])


@spaces_router.get("", response_model=list[SpaceResponse])
async def list_spaces(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取 Space 列表。

    权限规则：
        - admin: 返回所有 Space
        - 普通用户: 返回自己的 Space + 所有 public Space

    Args:
        current_user: 当前已认证用户（由 get_current_user 注入）。
        db: 异步数据库会话。

    Returns:
        Space 列表（SpaceResponse）。
    """
    if current_user.role == "admin":
        result = await db.execute(select(Space).order_by(Space.id))
    else:
        result = await db.execute(
            select(Space)
            .where(or_(Space.user_id == current_user.id, Space.visibility == "public"))
            .order_by(Space.id)
        )
    return result.scalars().all()


@spaces_router.post("", response_model=SpaceResponse, status_code=201)
async def create_space(
    data: SpaceCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建 Space。

    同一用户下不允许重名。

    Args:
        data: SpaceCreate payload。
        current_user: 当前用户（自动成为 owner）。
        db: 异步数据库会话。

    Returns:
        新创建的 Space。

    Raises:
        AppError(409): 同一用户下已存在同名 Space。
    """
    existing = await db.execute(
        select(Space).where(
            Space.user_id == current_user.id,
            Space.name == data.name,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise CommonErrors.RESOURCE_ALREADY_EXISTS(resource="Space", resource_id=data.name)

    space = Space(
        user_id=current_user.id,
        name=data.name,
        description=data.description,
        visibility=data.visibility,
        rate_limit=data.rate_limit,
    )
    db.add(space)
    await db.commit()
    await db.refresh(space)
    logger.info("创建 Space", user_id=current_user.id, space_id=space.id, name=data.name)
    return space


@spaces_router.get("/{space_id}", response_model=SpaceResponse)
async def get_space(space: Space = Depends(check_space_access)):
    """获取 Space 详情。

    访问权限由 check_space_access 依赖校验。

    Args:
        space: 已通过权限校验的 Space 对象。

    Returns:
        Space 详情。
    """
    return space


@spaces_router.put("/{space_id}", response_model=SpaceResponse)
async def update_space(
    data: SpaceUpdate,
    space: Space = Depends(check_space_access),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新 Space。

    仅 owner/admin 可写（public Space 的读者无写权限）。
    SpaceUpdate 中仅非 None 的字段会被应用。

    Args:
        data: SpaceUpdate payload。
        space: 已通过访问校验的 Space 对象。
        current_user: 当前用户。
        db: 异步数据库会话。

    Returns:
        更新后的 Space。

    Raises:
        AppError(403): 非 owner/admin 尝试写。
    """
    if space.user_id != current_user.id and not current_user.role == "admin":
        raise CommonErrors.ACCESS_FORBIDDEN(resource="Space")

    if data.name is not None:
        space.name = data.name
    if data.description is not None:
        space.description = data.description
    if data.visibility is not None:
        space.visibility = data.visibility
    if data.rate_limit is not None:
        space.rate_limit = data.rate_limit
    await db.commit()
    await db.refresh(space)
    return space


@spaces_router.delete("/{space_id}", status_code=204)
async def delete_space(
    request: Request,
    space: Space = Depends(check_space_access),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除 Space（应用层级联删除所有 KV + 清理缓存）。

    Args:
        request: FastAPI 请求对象，用于获取 app.state.cache。
        space: 已通过访问校验的 Space 对象。
        current_user: 当前用户。
        db: 异步数据库会话。

    Raises:
        AppError(403): 非 owner/admin。
    """
    if space.user_id != current_user.id and not current_user.role == "admin":
        raise CommonErrors.ACCESS_FORBIDDEN(resource="Space")

    await db.execute(delete(KvEntry).where(KvEntry.space_id == space.id))
    await db.delete(space)
    await db.commit()

    cache = request.app.state.cache
    await invalidate_space_cache(cache, space.id)
    logger.info("删除 Space", user_id=current_user.id, space_id=space.id)


# ============================================================
# Keys 路由
# ============================================================

keys_router = APIRouter(
    prefix="/api/kvstore/v1/spaces/{space_id}/keys",
    tags=["kvstore-keys"],
)


def _validate_json_value(value: str) -> None:
    """校验字符串是否为合法 JSON。

    Args:
        value: 待校验的字符串。

    Raises:
        AppError(400): 非法 JSON 格式。
    """
    try:
        json.loads(value)
    except (json.JSONDecodeError, TypeError) as e:
        raise AppError(
            "INVALID_JSON",
            f"JSON 格式错误: {e}",
            400,
        ) from e


# === 路由顺序很重要 ===
# /export 和 /import 必须在 /{key} 之前定义，
# 否则 GET /export 会被 /{key} 匹配为 key="export"。


@keys_router.get("", response_model=list[KvResponse])
async def list_keys(
    space_id: int,
    search: str | None = Query(None, description="按 key 模糊搜索"),
    space: Space = Depends(check_space_access),
    db: AsyncSession = Depends(get_db),
):
    """列出 Space 内的全部 KV 条目（支持搜索，不分页）。

    每个 Space 最多 50 个 KV，全量返回后由前端排序。

    Args:
        space_id: 路径参数，Space ID。
        search: 可选的搜索字符串（ilike key）。
        space: 已通过访问校验的 Space 对象。
        db: 异步数据库会话。

    Returns:
        KvResponse 列表（按 key 排序）。
    """
    query = select(KvEntry).where(KvEntry.space_id == space_id)
    if search:
        query = query.where(KvEntry.key.ilike(f"%{search}%"))
    result = await db.execute(query.order_by(KvEntry.key))
    return result.scalars().all()


@keys_router.post("", response_model=KvResponse, status_code=201)
async def create_key(
    space_id: int,
    data: KvCreate,
    request: Request,
    space: Space = Depends(check_space_access),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建 KV 条目。

    流程：限流检查（路由依赖）→ 写权限检查 → 配额检查 → JSON 校验（如适用）
         → 重名检查 → 写 DB → 失效缓存。

    Args:
        space_id: 路径参数，Space ID。
        data: KvCreate payload。
        request: FastAPI 请求对象。
        space: 已通过访问校验的 Space 对象。
        current_user: 当前已认证用户。
        db: 异步数据库会话。

    Returns:
        新创建的 KV 条目。

    Raises:
        AppError(429): 配额超限。
        AppError(400): JSON 格式错误。
        AppError(409): 同名 key 已存在。
        AppError(403): 非写权限（非 owner/admin 写他人 Space）。
    """
    # 限流：使用 space 的 rate_limit
    cache = request.app.state.cache
    await check_rate_limit(cache, space_id, space.rate_limit)
    # 仅 owner/admin 可写
    if space.user_id != current_user.id and not current_user.role == "admin":
        raise CommonErrors.ACCESS_FORBIDDEN(resource="Space")
    # 配额检查（每个 space 最多 50 个 KV）
    await check_quota(space_id, db)
    # JSON 校验
    if data.value_type == "json":
        _validate_json_value(data.value)
    # 重名检查
    existing = await db.execute(
        select(KvEntry).where(KvEntry.space_id == space_id, KvEntry.key == data.key)
    )
    if existing.scalar_one_or_none() is not None:
        raise CommonErrors.RESOURCE_ALREADY_EXISTS(
            resource="KV", resource_id=data.key
        )

    entry = KvEntry(
        space_id=space_id,
        key=data.key,
        value=data.value,
        description=data.description,
        value_type=data.value_type,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    # 写操作后失效缓存（防止脏读）
    cache = request.app.state.cache
    await invalidate_kv_cache(cache, space_id, data.key)
    logger.info("创建 KV", user_id=current_user.id, space_id=space_id, key=data.key)
    return entry


@keys_router.get("/export", response_model=list[KvResponse])
async def export_keys(
    space_id: int,
    space: Space = Depends(check_space_access),
    db: AsyncSession = Depends(get_db),
):
    """导出 Space 的所有 KV 条目。

    Args:
        space_id: 路径参数，Space ID。
        space: 已通过访问校验的 Space 对象。
        db: 异步数据库会话。

    Returns:
        KvResponse 列表（按 key 排序）。
    """
    result = await db.execute(
        select(KvEntry).where(KvEntry.space_id == space_id).order_by(KvEntry.key)
    )
    return result.scalars().all()


@keys_router.post("/import", response_model=dict, status_code=201)
async def import_keys(
    space_id: int,
    data: KvImportRequest,
    request: Request,
    space: Space = Depends(check_space_access),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """批量导入 KV 条目。

    支持 overwrite（覆盖已存在的）和 skip（跳过已存在的）两种策略。

    Args:
        space_id: 路径参数，Space ID。
        data: KvImportRequest payload。
        request: FastAPI 请求对象。
        space: 已通过访问校验的 Space 对象。
        current_user: 当前已认证用户。
        db: 异步数据库会话。

    Returns:
        {"imported": N, "skipped": N, "overwritten": N}

    Raises:
        AppError(403): 非写权限。
        AppError(400): JSON 格式错误。
    """
    cache = request.app.state.cache
    await check_rate_limit(cache, space_id, space.rate_limit)
    if space.user_id != current_user.id and not current_user.role == "admin":
        raise CommonErrors.ACCESS_FORBIDDEN(resource="Space")

    # 批量查询已存在的 key
    keys_to_import = [item.key for item in data.keys]
    existing_result = await db.execute(
        select(KvEntry).where(
            KvEntry.space_id == space_id,
            KvEntry.key.in_(keys_to_import),
        )
    )
    existing_map = {e.key: e for e in existing_result.scalars().all()}

    imported = 0
    skipped = 0
    overwritten = 0

    for item in data.keys:
        # JSON 校验
        if item.value_type == "json":
            _validate_json_value(item.value)
        if item.key in existing_map:
            if data.strategy == "overwrite":
                entry = existing_map[item.key]
                entry.value = item.value
                entry.description = item.description
                entry.value_type = item.value_type
                overwritten += 1
            else:
                skipped += 1
        else:
            db.add(
                KvEntry(
                    space_id=space_id,
                    key=item.key,
                    value=item.value,
                    description=item.description,
                    value_type=item.value_type,
                )
            )
            imported += 1

    await db.commit()
    # 批量失效该 Space 的所有缓存
    cache = request.app.state.cache
    await invalidate_space_cache(cache, space_id)
    logger.info(
        "批量导入 KV",
        user_id=current_user.id,
        space_id=space_id,
        imported=imported,
        skipped=skipped,
        overwritten=overwritten,
    )

    return {"imported": imported, "skipped": skipped, "overwritten": overwritten}


@keys_router.get("/{key}", response_model=KvResponse)
async def get_key(
    key: str,
    space_id: int,
    request: Request,
    space: Space = Depends(check_space_access),
    db: AsyncSession = Depends(get_db),
):
    """获取单个 KV（cache-aside 模式）。

    流程：先查 Redis 缓存 → 命中则直接返回 → 未命中查 DB → 回填缓存。

    Args:
        key: KV 条目的 key。
        space_id: 路径参数，Space ID。
        request: FastAPI 请求对象。
        space: 已通过访问校验的 Space 对象。
        db: 异步数据库会话。

    Returns:
        KvResponse。

    Raises:
        AppError(404): key 不存在。
    """
    cache = request.app.state.cache
    # 1. 先查缓存
    cached = await get_kv_cached(cache, space_id, key)
    if cached is not None:
        return cached
    # 2. 未命中查 DB
    result = await db.execute(
        select(KvEntry).where(KvEntry.space_id == space_id, KvEntry.key == key)
    )
    entry = result.scalar_one_or_none()
    if entry is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="KV", resource_id=key)
    # 3. 回填缓存
    response_data = KvResponse.model_validate(entry).model_dump(mode="json")
    await set_kv_cache(cache, space_id, key, response_data)
    return response_data


@keys_router.put("/{key}", response_model=KvResponse)
async def update_key(
    key: str,
    space_id: int,
    data: KvUpdate,
    request: Request,
    space: Space = Depends(check_space_access),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新 KV 条目。

    Args:
        key: KV 条目的 key。
        space_id: 路径参数，Space ID。
        data: KvUpdate payload。
        request: FastAPI 请求对象。
        space: 已通过访问校验的 Space 对象。
        current_user: 当前已认证用户。
        db: 异步数据库会话。

    Returns:
        更新后的 KV 条目。

    Raises:
        AppError(403): 非写权限。
        AppError(404): key 不存在。
        AppError(400): JSON 格式错误。
    """
    cache = request.app.state.cache
    await check_rate_limit(cache, space_id, space.rate_limit)
    if space.user_id != current_user.id and not current_user.role == "admin":
        raise CommonErrors.ACCESS_FORBIDDEN(resource="Space")
    if data.value_type == "json":
        _validate_json_value(data.value)

    result = await db.execute(
        select(KvEntry).where(KvEntry.space_id == space_id, KvEntry.key == key)
    )
    entry = result.scalar_one_or_none()
    if entry is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="KV", resource_id=key)

    entry.value = data.value
    entry.description = data.description
    entry.value_type = data.value_type
    await db.commit()
    await db.refresh(entry)
    # 失效缓存
    cache = request.app.state.cache
    await invalidate_kv_cache(cache, space_id, key)
    logger.info("更新 KV", user_id=current_user.id, space_id=space_id, key=key)
    return entry


@keys_router.delete("/{key}", status_code=204)
async def delete_key(
    key: str,
    space_id: int,
    request: Request,
    space: Space = Depends(check_space_access),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除 KV 条目。

    Args:
        key: KV 条目的 key。
        space_id: 路径参数，Space ID。
        request: FastAPI 请求对象。
        space: 已通过访问校验的 Space 对象。
        current_user: 当前已认证用户。
        db: 异步数据库会话。

    Raises:
        AppError(403): 非写权限。
        AppError(404): key 不存在。
    """
    cache = request.app.state.cache
    await check_rate_limit(cache, space_id, space.rate_limit)
    if space.user_id != current_user.id and not current_user.role == "admin":
        raise CommonErrors.ACCESS_FORBIDDEN(resource="Space")

    result = await db.execute(
        select(KvEntry).where(KvEntry.space_id == space_id, KvEntry.key == key)
    )
    entry = result.scalar_one_or_none()
    if entry is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="KV", resource_id=key)

    await db.delete(entry)
    await db.commit()
    # 失效缓存
    cache = request.app.state.cache
    await invalidate_kv_cache(cache, space_id, key)
    logger.info("删除 KV", user_id=current_user.id, space_id=space_id, key=key)
