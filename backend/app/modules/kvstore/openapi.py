"""OpenAPI 路由（token 鉴权）。

提供外部系统集成用的 KV 读写端点，通过 X-API-Token 头鉴权，
无需 JWT 登录流程。权限校验、限流、缓存与 JWT 路径完全一致。

端点：
    - GET  /api/openapi/v1/spaces/{space_id}/keys        — 获取 Space 全部 KV
    - GET  /api/openapi/v1/spaces/{space_id}/keys/{key}   — 获取单个 KV（cache-aside）
    - POST /api/openapi/v1/spaces/{space_id}/keys         — 创建 KV

鉴权：请求头 X-API-Token: <user.api_token>
"""

from fastapi import APIRouter, Depends, Query, Request
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import (
    MAX_KV_PER_SPACE,
    check_quota,
    check_space_access_token,
)
from app.modules.kvstore.models import KvEntry, Space
from app.modules.kvstore.schemas import KvCreate, KvResponse
from app.modules.kvstore.services import (
    check_rate_limit,
    get_kv_cached,
    invalidate_kv_cache,
    set_kv_cache,
)
from basic_tool.errors import AppError
from basic_tool.errors.codes import CommonErrors


openapi_router = APIRouter(prefix="/api/openapi/v1", tags=["openapi"])


@openapi_router.get("/spaces/{space_id}/keys", response_model=list[KvResponse])
async def op_list_keys(
    space_id: int,
    search: str | None = Query(None, description="按 key 模糊搜索"),
    ctx: tuple[Space, object] = Depends(check_space_access_token),
    db: AsyncSession = Depends(get_db),
):
    """获取 Space 内的全部 KV（token 鉴权）。

    权限：owner / admin / public space 可读。
    """
    space, user = ctx
    query = select(KvEntry).where(KvEntry.space_id == space_id)
    if search:
        query = query.where(KvEntry.key.ilike(f"%{search}%"))
    result = await db.execute(query.order_by(KvEntry.key))
    return result.scalars().all()


@openapi_router.get("/spaces/{space_id}/keys/{key}", response_model=KvResponse)
async def op_get_key(
    key: str,
    space_id: int,
    request: Request,
    ctx: tuple[Space, object] = Depends(check_space_access_token),
    db: AsyncSession = Depends(get_db),
):
    """获取单个 KV（token 鉴权，cache-aside）。

    权限：owner / admin / public space 可读。
    """
    space, user = ctx
    cache = request.app.state.cache
    cached = await get_kv_cached(cache, space_id, key)
    if cached is not None:
        return cached
    result = await db.execute(
        select(KvEntry).where(KvEntry.space_id == space_id, KvEntry.key == key)
    )
    entry = result.scalar_one_or_none()
    if entry is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="KV", resource_id=key)
    response_data = KvResponse.model_validate(entry).model_dump(mode="json")
    await set_kv_cache(cache, space_id, key, response_data)
    return response_data


@openapi_router.post("/spaces/{space_id}/keys", response_model=KvResponse, status_code=201)
async def op_create_key(
    space_id: int,
    data: KvCreate,
    request: Request,
    ctx: tuple[Space, object] = Depends(check_space_access_token),
    db: AsyncSession = Depends(get_db),
):
    """创建 KV（token 鉴权）。

    权限：仅 owner / admin 可写。
    限流：共享 space.rate_limit。
    配额：每个 space 最多 50 个 KV。
    """
    space, user = ctx
    cache = request.app.state.cache

    # 限流（共享 space 维度）
    await check_rate_limit(cache, space_id, space.rate_limit)

    # 写权限
    if space.user_id != user.id and user.role != "admin":
        raise CommonErrors.ACCESS_FORBIDDEN(resource="Space")

    # 配额
    await check_quota(space_id, db)

    # JSON 校验
    if data.value_type == "json":
        try:
            import json
            json.loads(data.value)
        except (ValueError, TypeError) as e:
            raise AppError("INVALID_JSON", f"JSON 格式错误: {e}", 400) from e

    # 重名检查
    existing = await db.execute(
        select(KvEntry).where(KvEntry.space_id == space_id, KvEntry.key == data.key)
    )
    if existing.scalar_one_or_none() is not None:
        raise CommonErrors.RESOURCE_ALREADY_EXISTS(resource="KV", resource_id=data.key)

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
    await invalidate_kv_cache(cache, space_id, data.key)
    logger.info("OpenAPI 创建 KV", user_id=user.id, space_id=space_id, key=data.key)
    return entry
