"""``check_rate_limit`` per-space 滑动窗口限流测试。

覆盖：
- 窗口内未达上限时全部放行
- 超限抛出 429 AppError
- 窗口过期后计数器重置
- 不同 space 相互隔离
"""

import asyncio

import pytest
from basic_tool.errors import AppError

from app.modules.kvstore.services import check_rate_limit


async def test_within_limit_all_pass(cache):
    """limit=3 时，连续 3 次请求均不抛异常。"""
    for _ in range(3):
        await check_rate_limit(cache, space_id=999, limit=3)


async def test_exceed_limit_raises_429(cache):
    """第 4 次请求（limit=3）应抛出 http_status=429 的 AppError。"""
    for _ in range(3):
        await check_rate_limit(cache, space_id=999, limit=3)
    with pytest.raises(AppError) as exc_info:
        await check_rate_limit(cache, space_id=999, limit=3)
    assert exc_info.value.http_status == 429


async def test_window_expiry_resets_counter(cache):
    """window=1 时，等待窗口过期后计数器应重置。"""
    await check_rate_limit(cache, space_id=998, limit=2, window=1)
    await check_rate_limit(cache, space_id=998, limit=2, window=1)
    with pytest.raises(AppError):
        await check_rate_limit(cache, space_id=998, limit=2, window=1)
    await asyncio.sleep(1.5)
    await check_rate_limit(cache, space_id=998, limit=2, window=1)
    await check_rate_limit(cache, space_id=998, limit=2, window=1)


async def test_per_space_isolation(cache):
    """不同 space 的限流计数器互不影响。"""
    await check_rate_limit(cache, space_id=1001, limit=1)
    with pytest.raises(AppError):
        await check_rate_limit(cache, space_id=1001, limit=1)
    await check_rate_limit(cache, space_id=1002, limit=1)
