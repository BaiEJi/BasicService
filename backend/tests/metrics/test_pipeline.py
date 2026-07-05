"""Metrics 管道状态和控制测试。

使用 mock producer/consumer 避免依赖真实 Redis/VM。
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from basic_tool.metric_consumer.models import ConsumerStats
from basic_tool.metric_producer.models import ProducerStats

pytestmark = pytest.mark.asyncio


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def mock_pipeline():
    """在 app.state 上注入 mock producer/consumer/reader。"""
    from app.main import app

    mock_producer = MagicMock()
    mock_producer.stats.return_value = ProducerStats(
        queue_depth=5,
        queue_capacity=10000,
        workers=4,
        total_written=1000,
        total_dropped=2,
    )
    mock_producer.scale_workers = AsyncMock()

    mock_consumer = MagicMock()
    mock_consumer.stats = AsyncMock(return_value=ConsumerStats(
        stream_length=100,
        pending=3,
        workers=2,
        total_consumed=990,
        total_acked=985,
        total_failed=5,
    ))
    mock_consumer.scale_workers = AsyncMock()

    mock_reader = MagicMock()
    mock_reader.query_instant = AsyncMock(return_value=[])

    app.state.producer = mock_producer
    app.state.consumer = mock_consumer
    app.state.reader = mock_reader

    yield

    if hasattr(app.state, "producer"):
        del app.state.producer
    if hasattr(app.state, "consumer"):
        del app.state.consumer
    if hasattr(app.state, "reader"):
        del app.state.reader


# ============================================================
# Pipeline Stats
# ============================================================


async def test_pipeline_stats(client, admin_token, mock_pipeline):
    """获取管道状态。"""
    resp = await client.get(
        "/api/metrics/v1/pipeline/stats", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["producer_queue_depth"] == 5
    assert data["producer_workers"] == 4
    assert data["producer_total_written"] == 1000
    assert data["consumer_stream_length"] == 100
    assert data["consumer_pending"] == 3
    assert data["consumer_total_failed"] == 5


async def test_pipeline_stats_no_components(client, admin_token):
    """无 producer/consumer 时返回全 0。"""
    resp = await client.get(
        "/api/metrics/v1/pipeline/stats", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["producer_workers"] == 0
    assert data["consumer_workers"] == 0


# ============================================================
# Pipeline Scale
# ============================================================


async def test_pipeline_scale_producers(client, admin_token, mock_pipeline):
    """扩容 producer。"""
    resp = await client.post(
        "/api/metrics/v1/pipeline/scale",
        json={"producers": 8},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    from app.main import app
    app.state.producer.scale_workers.assert_called_once_with(8)


async def test_pipeline_scale_consumers(client, admin_token, mock_pipeline):
    """扩容 consumer。"""
    resp = await client.post(
        "/api/metrics/v1/pipeline/scale",
        json={"consumers": 4},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    from app.main import app
    app.state.consumer.scale_workers.assert_called_once_with(4)


async def test_pipeline_scale_both(client, admin_token, mock_pipeline):
    """同时调整 producer 和 consumer。"""
    resp = await client.post(
        "/api/metrics/v1/pipeline/scale",
        json={"producers": 6, "consumers": 3},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    from app.main import app
    app.state.producer.scale_workers.assert_called_once_with(6)
    app.state.consumer.scale_workers.assert_called_once_with(3)


async def test_pipeline_scale_empty(client, admin_token, mock_pipeline):
    """空请求不调用 scale。"""
    resp = await client.post(
        "/api/metrics/v1/pipeline/scale",
        json={},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    from app.main import app
    app.state.producer.scale_workers.assert_not_called()
    app.state.consumer.scale_workers.assert_not_called()


# ============================================================
# Query Proxy (with mock reader)
# ============================================================


async def test_query_instant(client, admin_token, mock_pipeline):
    """PromQL 瞬时查询代理。"""
    from app.main import app

    mock_result = MagicMock()
    mock_result.metric = {"__name__": "up"}
    mock_result.values = [[1700000000, "1"]]
    app.state.reader.query_instant = AsyncMock(return_value=[mock_result])

    resp = await client.post(
        "/api/metrics/v1/query",
        json={"query": "up"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["results"]) == 1
    assert data["results"][0]["metric"]["__name__"] == "up"


async def test_query_range(client, admin_token, mock_pipeline):
    """PromQL 范围查询代理。"""
    from app.main import app

    mock_result = MagicMock()
    mock_result.metric = {"__name__": "up"}
    mock_result.values = [[1700000000, "1"], [1700000060, "1"]]
    app.state.reader.query_range = AsyncMock(return_value=[mock_result])

    resp = await client.post(
        "/api/metrics/v1/query_range",
        json={
            "query": "up",
            "start": "2024-07-04T12:00:00",
            "end": "2024-07-04T13:00:00",
            "step": "1m",
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["results"][0]["values"]) == 2


async def test_query_range_bad_date(client, admin_token, mock_pipeline):
    """非法日期格式返回 400。"""
    resp = await client.post(
        "/api/metrics/v1/query_range",
        json={
            "query": "up",
            "start": "bad-date",
            "end": "2024-07-04T13:00:00",
            "step": "1m",
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 400


async def test_label_values(client, admin_token, mock_pipeline):
    """标签值查询。"""
    from app.main import app

    app.state.reader.label_values = AsyncMock(return_value=["up", "http_requests_total"])

    resp = await client.get(
        "/api/metrics/v1/labels/__name__/values", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    assert resp.json()["values"] == ["up", "http_requests_total"]


async def test_metric_names(client, admin_token, mock_pipeline):
    """指标名查询。"""
    from app.main import app

    app.state.reader.label_values = AsyncMock(return_value=["up", "cpu_usage"])

    resp = await client.get(
        "/api/metrics/v1/metric_names", headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    assert "up" in resp.json()["values"]
