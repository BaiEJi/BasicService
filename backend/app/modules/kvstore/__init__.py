"""KV存储模块。

提供 Space 和 KV Entry 的完整管理功能，包含模型、Schema、服务、API 路由和 OpenAPI 路由。
"""

from app.modules.kvstore.api import keys_router, spaces_router
from app.modules.kvstore.openapi import openapi_router

__all__ = ["spaces_router", "keys_router", "openapi_router"]
