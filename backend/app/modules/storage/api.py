"""Storage API 路由。

提供用户个人文件的完整 CRUD 端点：
    - GET    /files            — 列出自己的文件（admin 可看他人），支持搜索 + 分页
    - POST   /files            — 上传文件（multipart/form-data），先配额检查后落盘
    - GET    /files/{id}       — 文件元信息（仅 owner/admin）
    - GET    /files/{id}/download — 下载文件内容（仅 owner/admin）
    - PUT    /files/{id}       — 重命名 / 改描述（仅 owner/admin）
    - DELETE /files/{id}       — 删除文件 + 物理文件（仅 owner/admin）
    - GET    /quota            — 当前用户配额用量

认证：所有端点需 JWT 登录。文件全部私有，无公开分享。
"""

from fastapi import APIRouter, Depends, File as FileParam, Form, Query, Request, UploadFile
from fastapi.responses import Response
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import check_file_access, check_file_quota, get_current_user
from app.modules.storage.models import File
from app.modules.storage.schemas import (
    FileListResponse,
    FileResponse,
    FileUpdate,
    QuotaResponse,
)
from app.modules.storage.services import generate_storage_key
from basic_tool.errors import AppError
from basic_tool.errors.codes import CommonErrors

files_router = APIRouter(prefix="/api/storage/v1/files", tags=["storage"])
quota_router = APIRouter(prefix="/api/storage/v1/quota", tags=["storage"])


@files_router.get("", response_model=FileListResponse)
async def list_files(
    search: str | None = Query(None, description="按 filename 模糊搜索"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: int | None = Query(None, description="查看指定用户（仅 admin）"),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """列出文件（admin 可指定 user_id 看他人，普通用户只能看自己）。

    Args:
        search: 按 filename 模糊搜索（ilike）。
        page: 页码（从 1 开始）。
        page_size: 每页数量（1-100）。
        user_id: 查看指定用户的文件（仅 admin 可用）。
        current_user: 当前已认证用户。
        db: 异步数据库会话。

    Returns:
        FileListResponse，含 items 和 total。
    """
    target_user_id = user_id if (user_id is not None and current_user.role == "admin") else current_user.id

    query = select(File).where(File.user_id == target_user_id)
    count_query = select(func.count(File.id)).where(File.user_id == target_user_id)

    if search:
        query = query.where(File.filename.ilike(f"%{search}%"))
        count_query = count_query.where(File.filename.ilike(f"%{search}%"))

    total = (await db.execute(count_query)).scalar_one()
    result = await db.execute(
        query.order_by(File.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    files = result.scalars().all()
    return {"items": files, "total": total}


@files_router.post("", response_model=FileResponse, status_code=201)
async def upload_file(
    request: Request,
    file: UploadFile = FileParam(..., description="要上传的文件"),
    description: str | None = Form(default=None, description="文件描述（可选）"),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传文件。

    流程：单文件大小检查 → 配额检查 → 文件名唯一性检查
         → 生成 storage_key → 物理落盘 → 写 DB（失败则回滚删除物理文件）。

    Args:
        request: FastAPI 请求对象，用于获取 app.state.storage。
        file: UploadFile（multipart/form-data）。
        description: 文件描述（可选）。
        current_user: 当前已认证用户（自动成为 owner）。
        db: 异步数据库会话。

    Returns:
        新创建的文件元信息（FileResponse）。

    Raises:
        AppError(413): 单文件超过 STORAGE_MAX_FILE_SIZE。
        AppError(429): 用户总配额超限。
        AppError(409): 同一用户下已存在同名文件。
    """
    data = await file.read()

    # 1. 单文件大小检查
    if len(data) > settings.storage_max_file_size:
        raise AppError(
            "FILE_TOO_LARGE",
            f"文件大小 {len(data)} 超过单文件上限 {settings.storage_max_file_size}",
            413,
            context={"size": len(data), "limit": settings.storage_max_file_size},
        )

    # 2. 配额检查
    await check_file_quota(current_user.id, len(data), db)

    # 3. filename 校验 + 唯一性检查
    filename = (file.filename or "untitled").strip()
    if not filename:
        raise CommonErrors.PARAM_INVALID(param="file", reason="文件名不能为空")

    existing = await db.execute(
        select(File).where(
            File.user_id == current_user.id,
            File.filename == filename,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise CommonErrors.RESOURCE_ALREADY_EXISTS(resource="File", resource_id=filename)

    # 4. 生成 storage_key 并落盘
    storage_key = generate_storage_key(current_user.id, filename)
    storage = request.app.state.storage
    await storage.put(storage_key, data, content_type=file.content_type)

    # 5. 写 DB（失败则回滚物理文件）
    entry = File(
        user_id=current_user.id,
        storage_key=storage_key,
        filename=filename,
        content_type=file.content_type,
        size=len(data),
        description=description,
    )
    db.add(entry)
    try:
        await db.commit()
        await db.refresh(entry)
    except Exception:
        await db.rollback()
        # best-effort 回滚物理文件
        try:
            await storage.delete(storage_key)
        except Exception:
            logger.warning("回滚物理文件失败", storage_key=storage_key, exc_info=True)
        raise

    logger.info(
        "上传文件",
        user_id=current_user.id,
        file_id=entry.id,
        filename=filename,
        size=len(data),
    )
    return entry


@files_router.get("/{file_id}", response_model=FileResponse)
async def get_file(file: File = Depends(check_file_access)):
    """获取文件元信息。

    Args:
        file: 已通过权限校验的 File 对象。

    Returns:
        文件元信息（FileResponse）。
    """
    return file


@files_router.get("/{file_id}/download")
async def download_file(
    file: File = Depends(check_file_access),
    request: Request = None,
):
    """下载文件内容。

    返回原始字节，带 Content-Disposition 触发浏览器下载。

    Args:
        file: 已通过权限校验的 File 对象。
        request: FastAPI 请求对象，用于获取 app.state.storage。

    Returns:
        Response，content 为文件字节，media_type 为 content_type。

    Raises:
        AppError(404): 物理文件丢失（DB 有记录但文件不存在）。
    """
    storage = request.app.state.storage
    try:
        data = await storage.get(file.storage_key)
    except FileNotFoundError:
        logger.error("物理文件丢失但 DB 有记录", file_id=file.id, storage_key=file.storage_key)
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="File content", resource_id=str(file.id))

    # RFC 6266: filename 用引号包裹，支持非 ASCII
    return Response(
        content=data,
        media_type=file.content_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{file.filename}"',
        },
    )


@files_router.put("/{file_id}", response_model=FileResponse)
async def update_file(
    data: FileUpdate,
    file: File = Depends(check_file_access),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """重命名 / 改描述（仅 owner/admin）。

    重命名时校验同一用户下 filename 唯一。

    Args:
        data: FileUpdate payload。
        file: 已通过权限校验的 File 对象。
        current_user: 当前已认证用户。
        db: 异步数据库会话。

    Returns:
        更新后的文件元信息。

    Raises:
        AppError(409): 重命名后与现有文件冲突。
    """
    if data.filename is not None:
        new_name = data.filename.strip()
        if not new_name:
            raise CommonErrors.PARAM_INVALID(param="filename", reason="文件名不能为空")
        if new_name != file.filename:
            dup = await db.execute(
                select(File).where(
                    File.user_id == file.user_id,
                    File.filename == new_name,
                )
            )
            if dup.scalar_one_or_none() is not None:
                raise CommonErrors.RESOURCE_ALREADY_EXISTS(resource="File", resource_id=new_name)
            file.filename = new_name

    if data.description is not None:
        file.description = data.description

    await db.commit()
    await db.refresh(file)
    logger.info("更新文件", user_id=current_user.id, file_id=file.id)
    return file


@files_router.delete("/{file_id}", status_code=204)
async def delete_file(
    request: Request,
    file: File = Depends(check_file_access),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除文件（DB + 物理文件）。

    先删 DB（事务），再 best-effort 删物理文件。
    即使物理文件删除失败，DB 已无记录，不影响用户体验。

    Args:
        request: FastAPI 请求对象。
        file: 已通过权限校验的 File 对象。
        current_user: 当前已认证用户。
        db: 异步数据库会话。
    """
    storage_key = file.storage_key
    await db.delete(file)
    await db.commit()

    storage = request.app.state.storage
    try:
        await storage.delete(storage_key)
    except FileNotFoundError:
        # 物理文件已不存在，DB 删了即可
        pass
    except Exception:
        logger.warning("删除物理文件失败", storage_key=storage_key, exc_info=True)

    logger.info("删除文件", user_id=current_user.id, file_id=file.id)


@quota_router.get("", response_model=QuotaResponse)
async def get_quota(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户的配额用量。

    Args:
        current_user: 当前已认证用户。
        db: 异步数据库会话。

    Returns:
        QuotaResponse，含 used / limit / file_count。
    """
    result = await db.execute(
        select(
            func.coalesce(func.sum(File.size), 0),
            func.count(File.id),
        ).where(File.user_id == current_user.id)
    )
    used, file_count = result.one()
    return {
        "used": used,
        "limit": settings.storage_user_quota,
        "file_count": file_count,
    }
