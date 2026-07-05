"""Storage 服务层。

提供物理存储 key 生成、人类可读大小格式化等纯工具函数。
配额检查和访问校验在 deps.py 中实现（依赖 DB 会话）。
"""

import pathlib
import uuid


def generate_storage_key(user_id: int, filename: str) -> str:
    """生成 SDK 存储中的物理 key。

    格式：``{user_id}/{uuid}{ext}``。

    用户目录隔离 + UUID 防碰撞，彻底规避 SDK put 静默覆盖同名文件的风险。
    保留原始扩展名，便于 SDK LocalBackend 在缺少 .ct sidecar 时推断类型，
    以及浏览器下载时的扩展名提示。

    Args:
        user_id: 所有者用户 ID。
        filename: 用户可见文件名（用于提取扩展名）。

    Returns:
        物理存储 key 字符串。
    """
    ext = pathlib.Path(filename).suffix.lower()
    return f"{user_id}/{uuid.uuid4().hex}{ext}"


def format_size(size: int) -> str:
    """将字节数格式化为人类可读字符串（如 ``1.5 MB``）。

    Args:
        size: 文件大小（字节）。

    Returns:
        人类可读的大小字符串。
    """
    if size < 1024:
        return f"{size} B"
    units = ["KB", "MB", "GB", "TB"]
    value = float(size)
    for unit in units:
        value /= 1024
        if value < 1024:
            return f"{value:.1f} {unit}"
    return f"{value:.1f} TB"
