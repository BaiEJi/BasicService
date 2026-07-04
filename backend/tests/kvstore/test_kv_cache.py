"""TDD 测试：KV 缓存服务（cache-aside）。

覆盖 set/get 命中、未命中、单条失效、Space 批量失效、TTL 过期。
使用真实 Redis（localhost:50001）通过 conftest 的 ``cache`` fixture。
"""

import asyncio

import pytest

from app.modules.kvstore.services import (
    _cache_key,
    get_kv_cached,
    invalidate_kv_cache,
    invalidate_space_cache,
    set_kv_cache,
)


pytestmark = pytest.mark.asyncio


async def test_set_then_get_roundtrip(cache):
    """set_kv_cache 写入后 get_kv_cached 应返回等价的 dict。"""
    payload = {"name": "alice", "n": 1, "tags": ["a", "b"]}
    await set_kv_cache(cache, space_id=10, key="user:1", value=payload, ttl=60)

    raw = await cache.get(_cache_key(10, "user:1"))
    assert raw is not None
    assert '"alice"' in raw

    got = await get_kv_cached(cache, space_id=10, key="user:1")
    assert got == payload


async def test_get_missing_returns_none(cache):
    """未命中的 key 应返回 None（cache-aside 未命中语义）。"""
    got = await get_kv_cached(cache, space_id=99, key="nope")
    assert got is None


async def test_invalidate_single_key(cache):
    """invalidate_kv_cache 后再读应返回 None。"""
    await set_kv_cache(cache, space_id=20, key="k1", value={"v": 1}, ttl=60)
    assert await get_kv_cached(cache, 20, "k1") == {"v": 1}

    await invalidate_kv_cache(cache, space_id=20, key="k1")
    assert await get_kv_cached(cache, 20, "k1") is None


async def test_invalidate_single_keeps_others(cache):
    """失效某 key 不应影响同 Space 下其它 key。"""
    await set_kv_cache(cache, space_id=21, key="a", value={"v": 1}, ttl=60)
    await set_kv_cache(cache, space_id=21, key="b", value={"v": 2}, ttl=60)

    await invalidate_kv_cache(cache, space_id=21, key="a")
    assert await get_kv_cached(cache, 21, "a") is None
    assert await get_kv_cached(cache, 21, "b") == {"v": 2}


async def test_invalidate_space_batch(cache):
    """invalidate_space_cache 应删除该 Space 下所有 kv:* key。

    同时验证不会误删其它 Space 的 key。
    """
    await set_kv_cache(cache, space_id=30, key="k1", value={"v": 1}, ttl=60)
    await set_kv_cache(cache, space_id=30, key="k2", value={"v": 2}, ttl=60)
    await set_kv_cache(cache, space_id=31, key="other", value={"v": 3}, ttl=60)

    await invalidate_space_cache(cache, space_id=30)

    assert await get_kv_cached(cache, 30, "k1") is None
    assert await get_kv_cached(cache, 30, "k2") is None
    assert await get_kv_cached(cache, 31, "other") == {"v": 3}


async def test_ttl_expiry(cache):
    """ttl=1 写入后等待 1.5s，应自动过期返回 None。"""
    await set_kv_cache(cache, space_id=40, key="ephemeral", value={"v": 1}, ttl=1)
    assert await get_kv_cached(cache, 40, "ephemeral") == {"v": 1}

    await asyncio.sleep(1.5)
    assert await get_kv_cached(cache, 40, "ephemeral") is None
