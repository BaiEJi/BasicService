"""Storage 模块测试专用 fixtures。

提供磁盘隔离的 Storage 实例（使用 tmp_path，每个测试独立目录）。
通过 _app_storage autouse fixture 挂到 app.state.storage，
供 API 端到端测试使用（类比全局 conftest 的 _app_cache）。
"""

import pytest
from basic_tool.storage import Storage, StorageConfig

from app.main import app


@pytest.fixture
async def storage_instance(tmp_path):
    """提供磁盘隔离的 Storage 实例。

    使用 pytest 内置 tmp_path（函数级，自动清理），
    确保 storage 写入的物理文件不污染项目目录。
    """
    base_dir = tmp_path / "storage"
    s = Storage(StorageConfig(base_dir=str(base_dir), auto_create_dir=True))
    await s.init()
    yield s
    await s.close()


@pytest.fixture(autouse=True)
async def _app_storage(storage_instance):
    """为每个 storage 测试初始化 app.state.storage。

    ASGITransport 不触发 FastAPI lifespan，因此 SDK 的 Storage
    不会自动 init。这里在每条用例前将其赋值。
    """
    app.state.storage = storage_instance
    yield
    if hasattr(app.state, "storage"):
        del app.state.storage
