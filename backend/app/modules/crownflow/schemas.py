"""CrownFlow Pydantic schemas。

请求/响应模型，与 CrownFlow 前端类型定义对齐。
响应不带 ApiResponse 包装层，直接返回业务对象。
"""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, field_validator


# ============================================================
# Category
# ============================================================


class CategoryBase(BaseModel):
    name: str
    icon: str | None = None
    color: str | None = None


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: str | None = None
    icon: str | None = None
    color: str | None = None


class CategoryResponse(CategoryBase):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ============================================================
# Subscription
# ============================================================

BillingCycle = Literal["monthly", "quarterly", "yearly", "custom"]


class SubscriptionBase(BaseModel):
    level: str | None = None
    price: Decimal
    currency: str = "CNY"
    billing_cycle: BillingCycle
    custom_days: int | None = None
    start_date: str
    end_date: str
    channel: str | None = None
    notes: str | None = None

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_date_format(cls, v: str) -> str:
        from datetime import datetime as dt

        try:
            dt.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError("日期格式错误，应为 YYYY-MM-DD")
        return v


class SubscriptionCreate(SubscriptionBase):
    pass


class SubscriptionUpdate(BaseModel):
    level: str | None = None
    price: float | None = None
    currency: str | None = None
    billing_cycle: BillingCycle | None = None
    custom_days: int | None = None
    start_date: str | None = None
    end_date: str | None = None
    channel: str | None = None
    notes: str | None = None


class SubscriptionResponse(BaseModel):
    id: int
    member_id: int
    level: str | None
    price: float
    currency: str
    billing_cycle: str
    custom_days: int | None
    start_date: str
    end_date: str
    channel: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    member_name: str | None = None

    model_config = {"from_attributes": True}


class SubscriptionListResponse(BaseModel):
    items: list[SubscriptionResponse]
    total: int


# ============================================================
# Member
# ============================================================


class MemberCreate(BaseModel):
    name: str
    category_id: int | None = None
    notes: str | None = None
    reminder_days: int | None = None
    subscription: SubscriptionCreate | None = None


class MemberUpdate(BaseModel):
    name: str | None = None
    category_id: int | None = None
    notes: str | None = None
    reminder_days: int | None = None


class MemberResponse(BaseModel):
    id: int
    name: str
    category_id: int | None
    category: CategoryResponse | None = None
    notes: str | None
    reminder_days: int
    latest_subscription: SubscriptionResponse | None = None
    status: str
    subscription_count: int
    total_spending: float
    total_duration_days: int
    created_at: datetime
    updated_at: datetime
    subscriptions: list[SubscriptionResponse] | None = None

    model_config = {"from_attributes": True}


class MemberListResponse(BaseModel):
    items: list[MemberResponse]
    total: int


# ============================================================
# Stats
# ============================================================


class OverviewResponse(BaseModel):
    total_members: int
    active_members: int
    monthly_spending: float
    yearly_spending: float


class CategoryStatItem(BaseModel):
    category_id: int
    category_name: str
    category_icon: str | None
    category_color: str | None
    total: float
    count: int
    percentage: float


class SpendingResponse(BaseModel):
    total: float
    daily_average: float
    by_currency: dict[str, float]
    categories: list[CategoryStatItem]


class SpendingDetail(BaseModel):
    subscription_id: int | None = None
    member_name: str
    level: str | None = None
    amount: float


class ByCategoryItem(BaseModel):
    category_id: int
    category_name: str
    category_icon: str | None
    category_color: str | None
    total: float
    percentage: float
    details: list[SpendingDetail]


class ByCategoryResponse(BaseModel):
    categories: list[ByCategoryItem]
    total: float


class CategorySummaryItem(BaseModel):
    category_id: int
    category_name: str
    category_icon: str | None
    category_color: str | None
    monthly_spending: float
    yearly_spending: float


class CategorySummaryResponse(BaseModel):
    categories: list[CategorySummaryItem]
    total_monthly: float
    total_yearly: float


class TrendCategoryDetail(BaseModel):
    category_id: int
    category_name: str
    category_color: str | None
    total: float
    subscriptions: list[SpendingDetail]


class TrendItem(BaseModel):
    date: str
    amount: float
    details: list[TrendCategoryDetail]


class TrendResponse(BaseModel):
    trend: list[TrendItem]


# ============================================================
# Reminders
# ============================================================


class ReminderItem(BaseModel):
    subscription_id: int
    member_id: int
    member_name: str
    level: str | None
    category_name: str | None
    category_icon: str | None
    category_color: str | None
    end_date: str
    days_remaining: int
    price: float
    currency: str


class ReminderListResponse(BaseModel):
    reminders: list[ReminderItem]
