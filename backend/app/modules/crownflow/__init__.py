"""CrownFlow 模块：会员订阅管理系统。

包含分类、会员、订阅 CRUD + 统计分析 + 到期提醒。
数据全局共享，所有登录用户可访问。
"""

from app.modules.crownflow.api import (
    categories_router,
    members_router,
    subscriptions_router,
)
from app.modules.crownflow.reminders import reminders_router
from app.modules.crownflow.stats import stats_router

__all__ = [
    "categories_router",
    "members_router",
    "subscriptions_router",
    "stats_router",
    "reminders_router",
]
