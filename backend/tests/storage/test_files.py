"""Storage Files API 端到端测试。

覆盖文件上传、下载、列表、重命名、删除的完整 CRUD + 权限 + 配额。
使用 ASGITransport 直接测试 FastAPI 应用。
"""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


def _auth_header(token: str) -> dict:
    """构造 Bearer token 请求头。"""
    return {"Authorization": f"Bearer {token}"}


def _make_upload(
    filename: str = "hello.txt",
    content: bytes = b"hello world",
    content_type: str = "text/plain",
    description: str | None = None,
) -> dict:
    """构造 multipart 上传参数（files + data）。"""
    files = {"file": (filename, content, content_type)}
    data = {}
    if description is not None:
        data["description"] = description
    return {"files": files, "data": data}


# ============================================================
# 上传 + 列表
# ============================================================


async def test_upload_success(client, admin_token):
    """admin 上传文件成功，返回完整元信息。"""
    upload = _make_upload(content=b"hello world", description="greeting")
    resp = await client.post(
        "/api/storage/v1/files",
        files=upload["files"],
        data=upload["data"],
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["filename"] == "hello.txt"
    assert body["size"] == 11
    assert body["content_type"] == "text/plain"
    assert body["description"] == "greeting"
    assert body["storage_key"].startswith("1/")  # admin user_id=1
    assert "id" in body


async def test_upload_default_content_type(client, admin_token):
    """不显式提供 content_type 时，FastAPI UploadFile 默认 application/octet-stream。"""
    files = {"file": ("data.bin", b"\x00\x01\x02", None)}
    resp = await client.post(
        "/api/storage/v1/files",
        files=files,
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 201, resp.text
    # FastAPI/Starlette 对未指定 content_type 的 UploadFile 默认填充 octet-stream
    assert resp.json()["content_type"] == "application/octet-stream"


async def test_list_own_files(client, admin_token, user_token):
    """普通用户只能看到自己的文件。"""
    # admin 上传
    await client.post(
        "/api/storage/v1/files",
        files=_make_upload("admin.txt", b"admin")["files"],
        headers=_auth_header(admin_token),
    )
    # user 上传
    await client.post(
        "/api/storage/v1/files",
        files=_make_upload("user.txt", b"user")["files"],
        headers=_auth_header(user_token),
    )

    # user 列表只有自己的
    resp = await client.get(
        "/api/storage/v1/files",
        headers=_auth_header(user_token),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["filename"] == "user.txt"


async def test_list_search(client, admin_token):
    """按文件名模糊搜索。"""
    for name in ["report.pdf", "photo.jpg", "report_v2.pdf"]:
        await client.post(
            "/api/storage/v1/files",
            files=_make_upload(name, b"x")["files"],
            headers=_auth_header(admin_token),
        )

    resp = await client.get(
        "/api/storage/v1/files?search=report",
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    for item in body["items"]:
        assert "report" in item["filename"]


# ============================================================
# 下载
# ============================================================


async def test_download_success(client, admin_token):
    """下载文件返回原始字节。"""
    upload = _make_upload("data.txt", b"file content here", "text/plain")
    resp = await client.post(
        "/api/storage/v1/files",
        files=upload["files"],
        headers=_auth_header(admin_token),
    )
    file_id = resp.json()["id"]

    resp = await client.get(
        f"/api/storage/v1/files/{file_id}/download",
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 200
    assert resp.content == b"file content here"
    assert "attachment" in resp.headers.get("content-disposition", "")


async def test_download_not_found(client, admin_token):
    """下载不存在的文件返回 404。"""
    resp = await client.get(
        "/api/storage/v1/files/9999/download",
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 404


# ============================================================
# 权限
# ============================================================


async def test_access_forbidden(client, admin_token, user_token):
    """普通用户不能访问 admin 的文件（403）。"""
    upload = _make_upload("secret.txt", b"secret")
    resp = await client.post(
        "/api/storage/v1/files",
        files=upload["files"],
        headers=_auth_header(admin_token),
    )
    file_id = resp.json()["id"]

    # user 尝试获取 → 403
    resp = await client.get(
        f"/api/storage/v1/files/{file_id}",
        headers=_auth_header(user_token),
    )
    assert resp.status_code == 403

    # user 尝试下载 → 403
    resp = await client.get(
        f"/api/storage/v1/files/{file_id}/download",
        headers=_auth_header(user_token),
    )
    assert resp.status_code == 403

    # user 尝试删除 → 403
    resp = await client.delete(
        f"/api/storage/v1/files/{file_id}",
        headers=_auth_header(user_token),
    )
    assert resp.status_code == 403


async def test_admin_can_access_others(client, admin_token, user_token):
    """admin 可以访问普通用户的文件。"""
    upload = _make_upload("user_file.txt", b"user data")
    resp = await client.post(
        "/api/storage/v1/files",
        files=upload["files"],
        headers=_auth_header(user_token),
    )
    file_id = resp.json()["id"]

    # admin 可以下载
    resp = await client.get(
        f"/api/storage/v1/files/{file_id}/download",
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 200
    assert resp.content == b"user data"


# ============================================================
# 更新 / 重命名
# ============================================================


async def test_rename_success(client, admin_token):
    """重命名文件成功。"""
    upload = _make_upload("old.txt", b"data")
    resp = await client.post(
        "/api/storage/v1/files",
        files=upload["files"],
        headers=_auth_header(admin_token),
    )
    file_id = resp.json()["id"]

    resp = await client.put(
        f"/api/storage/v1/files/{file_id}",
        json={"filename": "new.txt"},
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["filename"] == "new.txt"


async def test_rename_conflict(client, admin_token):
    """重命名为已存在的文件名 → 409。"""
    await client.post(
        "/api/storage/v1/files",
        files=_make_upload("a.txt", b"a")["files"],
        headers=_auth_header(admin_token),
    )
    resp = await client.post(
        "/api/storage/v1/files",
        files=_make_upload("b.txt", b"b")["files"],
        headers=_auth_header(admin_token),
    )
    b_id = resp.json()["id"]

    resp = await client.put(
        f"/api/storage/v1/files/{b_id}",
        json={"filename": "a.txt"},
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 409


async def test_update_description(client, admin_token):
    """更新文件描述。"""
    resp = await client.post(
        "/api/storage/v1/files",
        files=_make_upload("desc.txt", b"x", description="old")["files"],
        data={"description": "old"},
        headers=_auth_header(admin_token),
    )
    file_id = resp.json()["id"]

    resp = await client.put(
        f"/api/storage/v1/files/{file_id}",
        json={"description": "new desc"},
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["description"] == "new desc"


# ============================================================
# 删除
# ============================================================


async def test_delete_success(client, admin_token):
    """删除文件后，再获取返回 404。"""
    resp = await client.post(
        "/api/storage/v1/files",
        files=_make_upload("temp.txt", b"temp")["files"],
        headers=_auth_header(admin_token),
    )
    file_id = resp.json()["id"]

    resp = await client.delete(
        f"/api/storage/v1/files/{file_id}",
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 204

    resp = await client.get(
        f"/api/storage/v1/files/{file_id}",
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 404


async def test_delete_not_found(client, admin_token):
    """删除不存在的文件 → 404。"""
    resp = await client.delete(
        "/api/storage/v1/files/9999",
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 404


# ============================================================
# 配额
# ============================================================


async def test_get_quota(client, admin_token):
    """获取配额用量。"""
    await client.post(
        "/api/storage/v1/files",
        files=_make_upload("q.txt", b"12345")["files"],
        headers=_auth_header(admin_token),
    )

    resp = await client.get(
        "/api/storage/v1/quota",
        headers=_auth_header(admin_token),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["used"] == 5
    assert body["file_count"] == 1
    assert body["limit"] > 0
