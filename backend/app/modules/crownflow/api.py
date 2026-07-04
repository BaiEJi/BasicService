"""CrownFlow API 路由（Categories + Members + Subscriptions CRUD）。

从 CrownFlow Flask Blueprint 移植为 FastAPI async 端点。
认证：所有端点需 JWT 登录（get_current_user），数据全局共享。
"""

from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.database import get_db
from app.deps import get_current_user
from app.modules.crownflow.models import Category, Member, Subscription
from app.modules.crownflow.schemas import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
    MemberCreate,
    MemberListResponse,
    MemberResponse,
    MemberUpdate,
    SubscriptionCreate,
    SubscriptionListResponse,
    SubscriptionResponse,
    SubscriptionUpdate,
)
from app.modules.crownflow.services import convert_to_base
from basic_tool.errors import AppError
from basic_tool.errors.codes import CommonErrors

VALID_BILLING_CYCLES = ["monthly", "quarterly", "yearly", "custom"]
MAX_PAGE_SIZE = 100

categories_router = APIRouter(prefix="/api/crownflow/v1/categories", tags=["crownflow-categories"])
members_router = APIRouter(prefix="/api/crownflow/v1/members", tags=["crownflow-members"])
subscriptions_router = APIRouter(prefix="/api/crownflow/v1", tags=["crownflow-subscriptions"])


# ============================================================
# 辅助函数
# ============================================================


def _category_to_dict(cat: Category | None) -> dict | None:
    if cat is None:
        return None
    return {
        "id": cat.id,
        "name": cat.name,
        "icon": cat.icon,
        "color": cat.color,
        "created_at": cat.created_at,
    }


def _subscription_to_dict(sub: Subscription) -> dict:
    return {
        "id": sub.id,
        "member_id": sub.member_id,
        "level": sub.level,
        "price": float(sub.price) if sub.price else 0,
        "currency": sub.currency,
        "billing_cycle": sub.billing_cycle,
        "custom_days": sub.custom_days,
        "start_date": sub.start_date,
        "end_date": sub.end_date,
        "channel": sub.channel,
        "notes": sub.notes,
        "created_at": sub.created_at,
        "updated_at": sub.updated_at,
    }


def _build_member_dict(member: Member, include_subscriptions: bool = False) -> dict:
    """构建会员响应字典（含聚合字段）。

    聚合逻辑：status、latest_subscription、subscription_count、total_spending、total_duration_days。
    """
    today = datetime.now().strftime("%Y-%m-%d")

    subscriptions = sorted(member.subscriptions, key=lambda s: s.created_at, reverse=True) if member.subscriptions else []

    active_subscriptions = [s for s in subscriptions if s.end_date >= today]

    latest_subscription = None
    if active_subscriptions:
        latest_subscription = _subscription_to_dict(active_subscriptions[0])
    elif subscriptions:
        latest_subscription = _subscription_to_dict(subscriptions[0])

    status = "active" if active_subscriptions else "expired"

    total_spending = Decimal("0")
    total_duration_days = 0
    for s in subscriptions:
        price_cny = convert_to_base(s.price, s.currency) if s.price else Decimal("0")
        total_spending += price_cny
        start = datetime.strptime(s.start_date, "%Y-%m-%d")
        end = datetime.strptime(s.end_date, "%Y-%m-%d")
        total_duration_days += (end - start).days

    result = {
        "id": member.id,
        "name": member.name,
        "category_id": member.category_id,
        "category": _category_to_dict(member.category) if member.category else None,
        "notes": member.notes,
        "reminder_days": member.reminder_days,
        "latest_subscription": latest_subscription,
        "status": status,
        "subscription_count": len(subscriptions),
        "total_spending": float(total_spending.quantize(Decimal("0.01"))),
        "total_duration_days": total_duration_days,
        "created_at": member.created_at,
        "updated_at": member.updated_at,
    }

    if include_subscriptions:
        result["subscriptions"] = [_subscription_to_dict(s) for s in subscriptions]

    return result


def _validate_member_name(name: str | None) -> str:
    """校验会员名称，返回处理后的名称或抛出异常。"""
    if not name:
        raise AppError("VALIDATION_ERROR", "会员名称不能为空", 400)
    name = name.strip()
    if not name:
        raise AppError("VALIDATION_ERROR", "会员名称不能为空", 400)
    if len(name) > 100:
        raise AppError("VALIDATION_ERROR", "会员名称长度不能超过100字符", 422)
    return name


async def _validate_billing_cycle(billing_cycle: str, custom_days: int | None) -> int | None:
    """校验计费周期，custom 时必须有 custom_days。"""
    if billing_cycle not in VALID_BILLING_CYCLES:
        raise AppError("VALIDATION_ERROR", f"计费周期必须是 {', '.join(VALID_BILLING_CYCLES)}", 400)
    if billing_cycle == "custom":
        if custom_days is None:
            raise AppError("VALIDATION_ERROR", "自定义天数不能为空", 400)
        if custom_days <= 0:
            raise AppError("VALIDATION_ERROR", "自定义天数必须大于0", 400)
        return custom_days
    return None


async def _check_category_exists(category_id: int | None, db: AsyncSession) -> None:
    """分类存在性校验（仅当 category_id 为真值时）。"""
    if category_id:
        result = await db.execute(select(Category).where(Category.id == category_id))
        if result.scalar_one_or_none() is None:
            raise AppError("VALIDATION_ERROR", "分类不存在", 400)


# ============================================================
# Categories 端点
# ============================================================


@categories_router.get("", response_model=list[CategoryResponse])
async def list_categories(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """列出所有分类（按创建时间升序）。"""
    result = await db.execute(select(Category).order_by(Category.created_at))
    return result.scalars().all()


@categories_router.post("", response_model=CategoryResponse, status_code=201)
async def create_category(
    data: CategoryCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建分类。name 必填且唯一（≤50 字符）。"""
    name = data.name.strip()
    if not name:
        raise AppError("VALIDATION_ERROR", "分类名称不能为空", 400)
    if len(name) > 50:
        raise AppError("VALIDATION_ERROR", "分类名称长度不能超过50字符", 422)

    existing = await db.execute(select(Category).where(Category.name == name))
    if existing.scalar_one_or_none() is not None:
        raise AppError("VALIDATION_ERROR", "分类名称已存在", 409)

    cat = Category(name=name, icon=data.icon, color=data.color)
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return cat


@categories_router.put("/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: int,
    data: CategoryUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新分类。"""
    result = await db.execute(select(Category).where(Category.id == category_id))
    cat = result.scalar_one_or_none()
    if cat is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="分类", resource_id=str(category_id))

    if data.name is not None:
        name = data.name.strip()
        if not name:
            raise AppError("VALIDATION_ERROR", "分类名称不能为空", 400)
        if len(name) > 50:
            raise AppError("VALIDATION_ERROR", "分类名称长度不能超过50字符", 422)
        dup = await db.execute(
            select(Category).where(Category.name == name, Category.id != category_id)
        )
        if dup.scalar_one_or_none() is not None:
            raise AppError("VALIDATION_ERROR", "分类名称已存在", 409)
        cat.name = name

    if data.icon is not None:
        cat.icon = data.icon
    if data.color is not None:
        cat.color = data.color

    await db.commit()
    await db.refresh(cat)
    return cat


@categories_router.delete("/{category_id}")
async def delete_category(
    category_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除分类。有关联会员时拒绝。"""
    result = await db.execute(select(Category).where(Category.id == category_id))
    cat = result.scalar_one_or_none()
    if cat is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="分类", resource_id=str(category_id))

    count_result = await db.execute(
        select(func.count()).select_from(Member).where(Member.category_id == category_id)
    )
    if count_result.scalar_one() > 0:
        raise AppError("VALIDATION_ERROR", "该分类下存在会员，无法删除", 400)

    await db.delete(cat)
    await db.commit()
    return {"deleted": True}


# ============================================================
# Members 端点
# ============================================================


@members_router.get("", response_model=MemberListResponse)
async def list_members(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=MAX_PAGE_SIZE),
    keyword: str = Query("", description="按名称模糊搜索"),
    category_id: int | None = Query(None),
    status: str | None = Query(None),
    sort_by: str = Query("created_at"),
    order: str = Query("desc"),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """会员列表（分页/筛选/排序，含聚合字段）。"""
    valid_sort_fields = ["created_at", "name"]
    if sort_by not in valid_sort_fields:
        raise AppError("VALIDATION_ERROR", f"无效的排序字段，可选: {', '.join(valid_sort_fields)}", 422)

    today = datetime.now().strftime("%Y-%m-%d")

    # 基础查询（预加载分类和订阅）
    query = (
        select(Member)
        .options(joinedload(Member.category), joinedload(Member.subscriptions))
    )

    kw = keyword.strip()
    if kw:
        query = query.where(Member.name.ilike(f"%{kw}%"))
    if category_id:
        query = query.where(Member.category_id == category_id)

    # status 筛选（基于活跃订阅）
    if status:
        if status not in ("active", "expired"):
            raise AppError("VALIDATION_ERROR", "status 必须是 active 或 expired", 400)

        active_subq = (
            select(Subscription.member_id)
            .where(Subscription.end_date >= today)
            .distinct()
        )
        if status == "active":
            query = query.where(Member.id.in_(active_subq))
        else:
            query = query.where(~Member.id.in_(active_subq))

    # count（不带 joinedload，避免重复行）
    count_query = select(func.count(Member.id))
    if kw:
        count_query = count_query.where(Member.name.ilike(f"%{kw}%"))
    if category_id:
        count_query = count_query.where(Member.category_id == category_id)
    if status:
        if status == "active":
            count_query = count_query.where(Member.id.in_(active_subq))
        else:
            count_query = count_query.where(~Member.id.in_(active_subq))
    total = (await db.execute(count_query)).scalar_one()

    # 排序
    sort_col = getattr(Member, sort_by)
    query = query.order_by(sort_col.desc() if order == "desc" else sort_col.asc())

    # 分页
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    members = result.unique().scalars().all()

    return {"items": [_build_member_dict(m) for m in members], "total": total}


@members_router.get("/{member_id}", response_model=MemberResponse)
async def get_member(
    member_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """会员详情（含全部订阅记录）。"""
    result = await db.execute(
        select(Member)
        .options(joinedload(Member.category), joinedload(Member.subscriptions))
        .where(Member.id == member_id)
    )
    member = result.unique().scalar_one_or_none()
    if member is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="会员", resource_id=str(member_id))
    return _build_member_dict(member, include_subscriptions=True)


@members_router.post("", response_model=MemberResponse, status_code=201)
async def create_member(
    data: MemberCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建会员，可选同时创建首条订阅。"""
    name = _validate_member_name(data.name)
    await _check_category_exists(data.category_id, db)

    member = Member(
        name=name,
        category_id=data.category_id,
        notes=data.notes,
        reminder_days=data.reminder_days if data.reminder_days is not None else 7,
    )
    db.add(member)
    await db.flush()

    # 可选创建首条订阅
    if data.subscription:
        sub = data.subscription
        if sub.start_date > sub.end_date:
            raise AppError("VALIDATION_ERROR", "订阅开始日期不能大于结束日期", 400)
        custom_days = await _validate_billing_cycle(sub.billing_cycle, sub.custom_days)

        subscription = Subscription(
            member_id=member.id,
            level=sub.level,
            price=sub.price,
            currency=sub.currency,
            billing_cycle=sub.billing_cycle,
            custom_days=custom_days,
            start_date=sub.start_date,
            end_date=sub.end_date,
            channel=sub.channel,
            notes=sub.notes,
        )
        db.add(subscription)

    await db.commit()

    # 重新查询以加载关联
    result = await db.execute(
        select(Member)
        .options(joinedload(Member.category), joinedload(Member.subscriptions))
        .where(Member.id == member.id)
    )
    member = result.unique().scalar_one()
    return _build_member_dict(member, include_subscriptions=True)


@members_router.put("/{member_id}", response_model=MemberResponse)
async def update_member(
    member_id: int,
    data: MemberUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新会员主表信息。"""
    result = await db.execute(
        select(Member)
        .options(joinedload(Member.category), joinedload(Member.subscriptions))
        .where(Member.id == member_id)
    )
    member = result.unique().scalar_one_or_none()
    if member is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="会员", resource_id=str(member_id))

    if data.name is not None:
        member.name = _validate_member_name(data.name)
    if data.category_id is not None:
        await _check_category_exists(data.category_id, db)
        member.category_id = data.category_id
    if data.notes is not None:
        member.notes = data.notes
    if data.reminder_days is not None:
        member.reminder_days = data.reminder_days

    await db.commit()

    result = await db.execute(
        select(Member)
        .options(joinedload(Member.category), joinedload(Member.subscriptions))
        .where(Member.id == member_id)
    )
    member = result.unique().scalar_one()
    return _build_member_dict(member, include_subscriptions=True)


@members_router.delete("/{member_id}")
async def delete_member(
    member_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除会员（应用层级联删除订阅）。"""
    result = await db.execute(select(Member).where(Member.id == member_id))
    member = result.scalar_one_or_none()
    if member is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="会员", resource_id=str(member_id))

    # 级联删除订阅
    sub_result = await db.execute(
        select(Subscription).where(Subscription.member_id == member_id)
    )
    for sub in sub_result.scalars().all():
        await db.delete(sub)

    await db.delete(member)
    await db.commit()
    logger.info("删除会员及关联订阅", member_id=member_id)
    return {"deleted": True}


# ============================================================
# Subscriptions 端点
# ============================================================


@subscriptions_router.get("/members/{member_id}/subscriptions", response_model=SubscriptionListResponse)
async def list_subscriptions(
    member_id: int,
    status: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    sort_by: str = Query("created_at"),
    order: str = Query("desc"),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """会员订阅列表（可筛选/排序，不分页）。"""
    # 校验会员存在
    member_result = await db.execute(select(Member).where(Member.id == member_id))
    if member_result.scalar_one_or_none() is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="会员", resource_id=str(member_id))

    valid_sort_fields = ["created_at", "start_date", "end_date", "price"]
    if sort_by not in valid_sort_fields:
        raise AppError("VALIDATION_ERROR", f"无效的排序字段，可选: {', '.join(valid_sort_fields)}", 422)

    today = datetime.now().strftime("%Y-%m-%d")
    query = select(Subscription).where(Subscription.member_id == member_id)

    if status:
        if status not in ("active", "expired"):
            raise AppError("VALIDATION_ERROR", "status 必须是 active 或 expired", 400)
        if status == "active":
            query = query.where(Subscription.end_date >= today)
        else:
            query = query.where(Subscription.end_date < today)

    if start_date and end_date:
        if start_date > end_date:
            raise AppError("VALIDATION_ERROR", "开始日期不能大于结束日期", 400)
        query = query.where(
            Subscription.start_date <= end_date,
            Subscription.end_date >= start_date,
        )

    sort_col = getattr(Subscription, sort_by)
    query = query.order_by(sort_col.desc() if order == "desc" else sort_col.asc())

    result = await db.execute(query)
    items = result.scalars().all()

    return {"items": items, "total": len(items)}


@subscriptions_router.post("/members/{member_id}/subscriptions", response_model=SubscriptionResponse, status_code=201)
async def create_subscription(
    member_id: int,
    data: SubscriptionCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """为会员创建订阅（续费）。"""
    member_result = await db.execute(select(Member).where(Member.id == member_id))
    if member_result.scalar_one_or_none() is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="会员", resource_id=str(member_id))

    if data.start_date > data.end_date:
        raise AppError("VALIDATION_ERROR", "订阅开始日期不能大于结束日期", 400)

    if data.price < 0:
        raise AppError("VALIDATION_ERROR", "价格不能为负数", 422)

    custom_days = await _validate_billing_cycle(data.billing_cycle, data.custom_days)

    subscription = Subscription(
        member_id=member_id,
        level=data.level,
        price=data.price,
        currency=data.currency,
        billing_cycle=data.billing_cycle,
        custom_days=custom_days,
        start_date=data.start_date,
        end_date=data.end_date,
        channel=data.channel,
        notes=data.notes,
    )
    db.add(subscription)
    await db.commit()
    await db.refresh(subscription)
    return subscription


@subscriptions_router.get("/subscriptions/{sub_id}", response_model=SubscriptionResponse)
async def get_subscription(
    sub_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """订阅详情。"""
    result = await db.execute(
        select(Subscription)
        .options(joinedload(Subscription.member))
        .where(Subscription.id == sub_id)
    )
    sub = result.unique().scalar_one_or_none()
    if sub is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="订阅", resource_id=str(sub_id))

    resp = _subscription_to_dict(sub)
    resp["member_name"] = sub.member.name if sub.member else None
    return resp


@subscriptions_router.put("/subscriptions/{sub_id}", response_model=SubscriptionResponse)
async def update_subscription(
    sub_id: int,
    data: SubscriptionUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新订阅。"""
    result = await db.execute(select(Subscription).where(Subscription.id == sub_id))
    sub = result.scalar_one_or_none()
    if sub is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="订阅", resource_id=str(sub_id))

    if data.billing_cycle is not None:
        if data.billing_cycle not in VALID_BILLING_CYCLES:
            raise AppError("VALIDATION_ERROR", f"计费周期必须是 {', '.join(VALID_BILLING_CYCLES)}", 400)
        if data.billing_cycle == "custom":
            cd = data.custom_days if data.custom_days is not None else sub.custom_days
            if cd is None or cd <= 0:
                raise AppError("VALIDATION_ERROR", "自定义天数不能为空且必须大于0", 400)
        sub.billing_cycle = data.billing_cycle
        if data.billing_cycle != "custom":
            sub.custom_days = None

    if data.level is not None:
        sub.level = data.level
    if data.price is not None:
        if data.price < 0:
            raise AppError("VALIDATION_ERROR", "价格不能为负数", 422)
        sub.price = data.price
    if data.currency is not None:
        sub.currency = data.currency
    if data.custom_days is not None:
        sub.custom_days = data.custom_days
    if data.channel is not None:
        sub.channel = data.channel
    if data.notes is not None:
        sub.notes = data.notes

    # 日期校验（合并新旧值）
    new_start = data.start_date if data.start_date is not None else sub.start_date
    new_end = data.end_date if data.end_date is not None else sub.end_date
    if new_start > new_end:
        raise AppError("VALIDATION_ERROR", "订阅开始日期不能大于结束日期", 400)
    sub.start_date = new_start
    sub.end_date = new_end

    await db.commit()
    await db.refresh(sub)
    return sub


@subscriptions_router.delete("/subscriptions/{sub_id}")
async def delete_subscription(
    sub_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除订阅。"""
    result = await db.execute(select(Subscription).where(Subscription.id == sub_id))
    sub = result.scalar_one_or_none()
    if sub is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(resource="订阅", resource_id=str(sub_id))

    await db.delete(sub)
    await db.commit()
    return {"deleted": True}
