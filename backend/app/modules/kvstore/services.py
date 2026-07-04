"""KV存储服务层。

合并缓存服务（cache-aside 模式）和 per-space 滑动窗口限流服务。

缓存功能：
    - 单条 KV 的缓存读写（get/set）
    - 单条 KV 的缓存失效
    - 整个 Space 的缓存批量失效

限流功能：
    - 基于 Redis Sorted Set 的精确滑动窗口限流
    - 以 space_id 为维度，所有用户共享该 space 的限流配额
    - limit 从 space.rate_limit 读取

Redis key 命名约定：
    - 缓存：``kv:{space_id}:{key}``
    - 限流：``rate:space:{space_id}``
"""

import secrets
import time

from loguru import logger

from basic_tool.errors.codes import CommonErrors
from basic_tool.redis.client import Cache


# === 缓存服务 ===


def _cache_key(space_id: int, key: str) -> str:
    """构造 Redis 缓存 key。

    Args:
        space_id: Space ID。
        key: KV 条目的 key。

    Returns:
        Redis 缓存 key 字符串，格式为 ``kv:{space_id}:{key}``。
    """
    return f"kv:{space_id}:{key}"


async def get_kv_cached(cache: Cache, space_id: int, key: str) -> dict | None:
    """从缓存读取一条 KV。

    实现 cache-aside 模式的读侧：命中则返回缓存数据，未命中返回 None
    （由调用方查询数据库并调用 ``set_kv_cache`` 回填缓存）。

    Args:
        cache: SDK Cache 实例（已 init）。
        space_id: Space ID。
        key: KV 条目的 key。

    Returns:
        命中时返回缓存的 dict；未命中返回 None。
    """
    result = await cache.get_json(_cache_key(space_id, key))
    if result is not None:
        logger.debug("缓存命中", key=key, space_id=space_id)
    else:
        logger.debug("缓存未命中", key=key, space_id=space_id)
    return result


async def set_kv_cache(cache: Cache, space_id: int, key: str, value: dict, ttl: int = 300) -> None:
    """写入一条 KV 缓存。

    Args:
        cache: SDK Cache 实例。
        space_id: Space ID。
        key: KV 条目的 key。
        value: 要缓存的 dict（会被 orjson 序列化）。
        ttl: 缓存过期时间（秒），默认 300 秒。
    """
    await cache.set_json(_cache_key(space_id, key), value, ex=ttl)


async def invalidate_kv_cache(cache: Cache, space_id: int, key: str) -> None:
    """失效单条 KV 缓存。

    在写操作（创建/更新/删除 KV）后必须调用，避免脏数据。

    Args:
        cache: SDK Cache 实例。
        space_id: Space ID。
        key: KV 条目的 key。
    """
    logger.debug("失效单条缓存", space_id=space_id, key=key)
    await cache.delete(_cache_key(space_id, key))


async def invalidate_space_cache(cache: Cache, space_id: int) -> None:
    """批量失效一个 Space 下的所有 KV 缓存。

    在删除 Space、批量导入等场景调用。

    Args:
        cache: SDK Cache 实例。
        space_id: Space ID。
    """
    logger.debug("失效 Space 全部缓存", space_id=space_id)
    pattern = f"kv:{space_id}:*"
    async for redis_key in cache.scan_iter(match=pattern):
        await cache.delete(redis_key)


# === 限流服务 ===


def _rate_key(space_id: int) -> str:
    """构造限流 Redis key。

    以 space_id 为维度，所有用户共享该 space 的限流配额。

    Args:
        space_id: Space ID。

    Returns:
        Redis key 字符串，格式为 ``rate:space:{space_id}``。
    """
    return f"rate:space:{space_id}"


async def check_rate_limit(
    cache: Cache, space_id: int, limit: int, window: int = 60
) -> None:
    """检查指定 Space 的限流（滑动窗口，所有用户共享）。

    使用 Redis Sorted Set 实现滑动窗口：清除窗口外的旧请求记录，
    统计当前窗口内的请求数，超限则抛出 429 AppError。
    key 以 space_id 为维度，因此对该 space 的所有写操作（无论来自哪个用户）
    共享同一个计数器。

    Args:
        cache: SDK Cache 实例（已 init）。
        space_id: Space ID（限流以 space 为维度）。
        limit: 窗口内允许的最大请求数（从 space.rate_limit 读取）。
        window: 时间窗口大小（秒），默认 60 秒。

    Raises:
        AppError: 当窗口内请求数已达上限时，http_status=429，
            code=RATE_LIMITED，context 包含 limit 和 window。
    """
    key = _rate_key(space_id)
    now = time.time()
    client = cache.client

    # 1. 清除窗口外的旧记录
    await client.zremrangebyscore(key, 0, now - window)
    # 2. 统计当前窗口内的请求数
    count = await client.zcard(key)
    # 3. 超限则拒绝
    if count >= limit:
        logger.warning("触发限流", space_id=space_id, count=count, limit=limit)
        raise CommonErrors.RATE_LIMITED(limit=limit, window=window)
    # 4. 记录本次请求（member 用 secrets 防止同一毫秒请求覆盖）
    member = f"{now}:{secrets.token_hex(4)}"
    await client.zadd(key, {member: now})
    # 5. 刷新 key 过期时间
    await client.expire(key, window)
