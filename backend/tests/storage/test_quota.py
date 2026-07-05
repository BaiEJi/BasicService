"""Storage 配额测试。

验证单文件大小限制和用户总配额限制。
"""

from unittest.mock import patch

from app.config import settings


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _make_upload(content: bytes, filename: str = "big.bin"):
    return {"file": (filename, content, "application/octet-stream")}


async def test_single_file_too_large(client, admin_token):
    """单文件超过 STORAGE_MAX_FILE_SIZE → 413。"""
    # 构造恰好超限的大小
    oversize = settings.storage_max_file_size + 1
    content = b"\x00" * oversize

    resp = await client.post(
        "/api/storage/v1/files",
        files=_make_upload(content),
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 413


async def test_single_file_at_limit(client, admin_token):
    """单文件恰好等于上限 → 成功。"""
    exact = settings.storage_max_file_size
    content = b"\x00" * exact

    resp = await client.post(
        "/api/storage/v1/files",
        files=_make_upload(content),
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["size"] == exact


async def test_total_quota_exceeded(client, admin_token):
    """用户总配额超限 → 429。

    通过临时调低 storage_user_quota 模拟配额耗尽，
    避免实际上传 1GB 数据。
    """
    # 先上传一个小文件占用部分配额
    resp = await client.post(
        "/api/storage/v1/files",
        files=_make_upload(b"first file", "a.txt"),
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 201

    # 临时将配额设为极小值（10 字节），再上传必然超限
    with patch.object(settings, "storage_user_quota", 10):
        resp = await client.post(
            "/api/storage/v1/files",
            files=_make_upload(b"second file that exceeds", "b.txt"),
            headers=_auth_header(admin_token),
        )
    assert resp.status_code == 429


async def test_quota_freed_after_delete(client, admin_token):
    """删除文件后配额回收。"""
    # 上传
    resp = await client.post(
        "/api/storage/v1/files",
        files=_make_upload(b"temporary data", "tmp.txt"),
        headers=_auth_header(admin_token),
    )
    file_id = resp.json()["id"]

    # 检查配额
    resp = await client.get(
        "/api/storage/v1/quota",
        headers=_auth_header(admin_token),
    )
    assert resp.json()["used"] == 14
    assert resp.json()["file_count"] == 1

    # 删除
    await client.delete(
        f"/api/storage/v1/files/{file_id}",
        headers=_auth_header(admin_token),
    )

    # 配额归零
    resp = await client.get(
        "/api/storage/v1/quota",
        headers=_auth_header(admin_token),
    )
    assert resp.json()["used"] == 0
    assert resp.json()["file_count"] == 0
