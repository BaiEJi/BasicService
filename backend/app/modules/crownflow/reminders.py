"""CrownFlow 到期提醒 API。

2 个端点：upcoming（即将到期）和 all（所有未过期）。
"""

from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.database import get_db
from app.deps import get_current_user
from app.modules.crownflow.models import Member, Subscription
from app.modules.crownflow.schemas import ReminderListResponse

reminders_router = APIRouter(prefix="/api/crownflow/v1/reminders", tags=["crownflow-reminders"])


def _build_reminder(sub: Subscription, member: Member | None) -> dict:
    """构建提醒项。"""
    today = datetime.now().date()
    end_date = datetime.strptime(sub.end_date, "%Y-%m-%d").date()
    days_remaining = (end_date - today).days

    cat = member.category if member else None
    return {
        "subscription_id": sub.id,
        "member_id": sub.member_id,
        "member_name": member.name if member else "未知",
        "level": sub.level,
        "category_name": cat.name if cat else None,
        "category_icon": cat.icon if cat else None,
        "category_color": cat.color if cat else None,
        "end_date": sub.end_date,
        "days_remaining": days_remaining,
        "price": sub.price,
        "currency": sub.currency,
    }


@reminders_router.get("/upcoming", response_model=ReminderListResponse)
async def get_upcoming_reminders(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """即将到期的订阅提醒（days_remaining <= member.reminder_days）。"""
    today = datetime.now().strftime("%Y-%m-%d")

    result = await db.execute(
        select(Subscription)
        .options(joinedload(Subscription.member).joinedload(Member.category))
        .where(Subscription.end_date >= today)
        .order_by(Subscription.end_date)
    )
    subscriptions = result.unique().scalars().all()

    reminders = []
    for sub in subscriptions:
        member = sub.member
        if not member:
            continue
        item = _build_reminder(sub, member)
        if item["days_remaining"] <= member.reminder_days:
            reminders.append(item)

    reminders.sort(key=lambda x: x["days_remaining"])
    return {"reminders": reminders}


@reminders_router.get("/all", response_model=ReminderListResponse)
async def get_all_active_subscriptions(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """所有未过期订阅（用于日历视图）。"""
    today = datetime.now().strftime("%Y-%m-%d")

    result = await db.execute(
        select(Subscription)
        .options(joinedload(Subscription.member).joinedload(Member.category))
        .where(Subscription.end_date >= today)
        .order_by(Subscription.end_date)
    )
    subscriptions = result.unique().scalars().all()

    reminders = []
    for sub in subscriptions:
        member = sub.member
        if not member:
            continue
        reminders.append(_build_reminder(sub, member))

    reminders.sort(key=lambda x: x["days_remaining"])
    return {"reminders": reminders}
