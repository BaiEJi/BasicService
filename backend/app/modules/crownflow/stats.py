"""CrownFlow 统计分析 API。

5 个端点：overview / spending / by-category / category-summary / trend。
核心计算：日均支出 × 重叠天数，多币种折算 CNY。
"""

from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.database import get_db
from app.deps import get_current_user
from app.modules.crownflow.models import Member, Subscription
from app.modules.crownflow.schemas import (
    ByCategoryResponse,
    CategorySummaryResponse,
    OverviewResponse,
    SpendingResponse,
    TrendResponse,
)
from app.modules.crownflow.services import calculate_daily_rate, calculate_overlap_days, convert_to_base
from basic_tool.errors import AppError

stats_router = APIRouter(prefix="/api/crownflow/v1/stats", tags=["crownflow-stats"])


async def _load_subscriptions(db: AsyncSession, start_date: str | None = None, end_date: str | None = None) -> list[Subscription]:
    """加载订阅记录（预加载会员和分类），按日期范围过滤。"""
    query = (
        select(Subscription)
        .options(joinedload(Subscription.member).joinedload(Member.category))
    )
    if start_date and end_date:
        query = query.where(
            Subscription.end_date >= start_date,
            Subscription.start_date <= end_date,
        )
    result = await db.execute(query)
    return result.unique().scalars().all()


@stats_router.get("/overview", response_model=OverviewResponse)
async def get_overview(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """概览：总数/活跃数/月支出/年支出。"""
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    month_start = now.replace(day=1).strftime("%Y-%m-%d")
    month_end = (now.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    month_end_str = month_end.strftime("%Y-%m-%d")
    year_start = now.replace(month=1, day=1).strftime("%Y-%m-%d")
    year_end = now.replace(month=12, day=31).strftime("%Y-%m-%d")

    total_members = (await db.execute(select(func.count(Member.id)))).scalar_one()

    active_result = await db.execute(
        select(func.count()).select_from(
            select(Subscription.member_id)
            .where(Subscription.end_date >= today)
            .distinct()
            .subquery()
        )
    )
    active_members = active_result.scalar_one()

    subscriptions = await _load_subscriptions(db, year_start, year_end)

    monthly_spending = Decimal("0")
    yearly_spending = Decimal("0")

    for sub in subscriptions:
        daily_rate = calculate_daily_rate(sub.price, sub.billing_cycle, sub.custom_days, sub.start_date)
        daily_rate_cny = convert_to_base(daily_rate, sub.currency)

        monthly_spending += daily_rate_cny * Decimal(
            calculate_overlap_days(sub.start_date, sub.end_date, month_start, month_end_str)
        )
        yearly_spending += daily_rate_cny * Decimal(
            calculate_overlap_days(sub.start_date, sub.end_date, year_start, year_end)
        )

    return {
        "total_members": total_members,
        "active_members": active_members,
        "monthly_spending": float(monthly_spending.quantize(Decimal("0.01"))),
        "yearly_spending": float(yearly_spending.quantize(Decimal("0.01"))),
    }


@stats_router.get("/spending", response_model=SpendingResponse)
async def get_spending(
    start_date: str = Query(...),
    end_date: str = Query(...),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """区间支出统计。"""
    if start_date > end_date:
        raise AppError("VALIDATION_ERROR", "开始日期不能大于结束日期", 400)

    subscriptions = await _load_subscriptions(db, start_date, end_date)

    total = Decimal("0")
    by_currency: dict[str, Decimal] = defaultdict(Decimal)
    category_stats: dict[tuple, dict] = defaultdict(lambda: {"total": Decimal("0"), "count": 0})

    for sub in subscriptions:
        daily_rate = calculate_daily_rate(sub.price, sub.billing_cycle, sub.custom_days, sub.start_date)
        daily_rate_cny = convert_to_base(daily_rate, sub.currency)
        overlap = calculate_overlap_days(sub.start_date, sub.end_date, start_date, end_date)
        spending = daily_rate_cny * Decimal(overlap)
        total += spending
        by_currency[sub.currency] += daily_rate * Decimal(overlap)

        member = sub.member
        if member and member.category_id:
            cat = member.category
            cat_key = (member.category_id, cat.name if cat else "未分类", cat.icon if cat else None, cat.color if cat else None)
            category_stats[cat_key]["total"] += spending
            category_stats[cat_key]["count"] += 1

    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")
    total_days = (end_dt - start_dt).days + 1
    daily_average = total / Decimal(total_days) if total_days > 0 else Decimal("0")

    categories_data = []
    for (cat_id, cat_name, cat_icon, cat_color), stats in category_stats.items():
        percentage = float(stats["total"] / total * 100) if total > 0 else 0
        categories_data.append({
            "category_id": cat_id,
            "category_name": cat_name,
            "category_icon": cat_icon,
            "category_color": cat_color,
            "total": float(stats["total"].quantize(Decimal("0.01"))),
            "count": stats["count"],
            "percentage": round(percentage, 2),
        })
    categories_data.sort(key=lambda x: x["total"], reverse=True)

    return {
        "total": float(total.quantize(Decimal("0.01"))),
        "daily_average": float(daily_average.quantize(Decimal("0.01"))),
        "by_currency": {k: float(v.quantize(Decimal("0.01"))) for k, v in by_currency.items()},
        "categories": categories_data,
    }


@stats_router.get("/by-category", response_model=ByCategoryResponse)
async def get_by_category(
    start_date: str = Query(...),
    end_date: str = Query(...),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """按分类统计支出（含每条订阅明细）。"""
    if start_date > end_date:
        raise AppError("VALIDATION_ERROR", "开始日期不能大于结束日期", 400)

    subscriptions = await _load_subscriptions(db, start_date, end_date)

    category_totals: dict[int, Decimal] = defaultdict(Decimal)
    category_details: dict[int, list] = defaultdict(list)
    category_meta: dict[int, object] = {}
    total = Decimal("0")

    for sub in subscriptions:
        daily_rate = calculate_daily_rate(sub.price, sub.billing_cycle, sub.custom_days, sub.start_date)
        daily_rate_cny = convert_to_base(daily_rate, sub.currency)
        overlap = calculate_overlap_days(sub.start_date, sub.end_date, start_date, end_date)
        spending = daily_rate_cny * Decimal(overlap)
        total += spending

        member = sub.member
        if member and member.category_id:
            category_totals[member.category_id] += spending
            category_details[member.category_id].append({
                "subscription_id": sub.id,
                "member_name": member.name,
                "level": sub.level,
                "amount": float(spending.quantize(Decimal("0.01"))),
            })
            if member.category and member.category_id not in category_meta:
                category_meta[member.category_id] = member.category

    result = []
    for cat_id, cat_total in category_totals.items():
        category = category_meta.get(cat_id)
        if category:
            percentage = float(cat_total / total * 100) if total > 0 else 0
            result.append({
                "category_id": cat_id,
                "category_name": category.name,
                "category_icon": category.icon,
                "category_color": category.color,
                "total": float(cat_total.quantize(Decimal("0.01"))),
                "percentage": round(percentage, 2),
                "details": sorted(category_details[cat_id], key=lambda x: x["amount"], reverse=True),
            })

    result.sort(key=lambda x: x["total"], reverse=True)
    return {"categories": result, "total": float(total.quantize(Decimal("0.01")))}


@stats_router.get("/category-summary", response_model=CategorySummaryResponse)
async def get_category_summary(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """各分类本月+年度支出汇总。"""
    now = datetime.now()
    month_start = now.replace(day=1).strftime("%Y-%m-%d")
    month_end = (now.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    month_end_str = month_end.strftime("%Y-%m-%d")
    year_start = now.replace(month=1, day=1).strftime("%Y-%m-%d")
    year_end = now.replace(month=12, day=31).strftime("%Y-%m-%d")

    subscriptions = await _load_subscriptions(db, year_start, year_end)

    category_monthly: dict[int, Decimal] = defaultdict(Decimal)
    category_yearly: dict[int, Decimal] = defaultdict(Decimal)
    category_meta: dict[int, object] = {}
    total_monthly = Decimal("0")
    total_yearly = Decimal("0")

    for sub in subscriptions:
        daily_rate = calculate_daily_rate(sub.price, sub.billing_cycle, sub.custom_days, sub.start_date)
        daily_rate_cny = convert_to_base(daily_rate, sub.currency)

        member = sub.member
        if member and member.category_id:
            cat_id = member.category_id
            month_overlap = calculate_overlap_days(sub.start_date, sub.end_date, month_start, month_end_str)
            month_spending = daily_rate_cny * Decimal(month_overlap)
            category_monthly[cat_id] += month_spending
            total_monthly += month_spending

            year_overlap = calculate_overlap_days(sub.start_date, sub.end_date, year_start, year_end)
            year_spending = daily_rate_cny * Decimal(year_overlap)
            category_yearly[cat_id] += year_spending
            total_yearly += year_spending

            if member.category and cat_id not in category_meta:
                category_meta[cat_id] = member.category

    result = []
    for cat_id in category_meta:
        cat = category_meta[cat_id]
        result.append({
            "category_id": cat_id,
            "category_name": cat.name,
            "category_icon": cat.icon,
            "category_color": cat.color,
            "monthly_spending": float(category_monthly[cat_id].quantize(Decimal("0.01"))),
            "yearly_spending": float(category_yearly[cat_id].quantize(Decimal("0.01"))),
        })
    result.sort(key=lambda x: x["yearly_spending"], reverse=True)

    return {
        "categories": result,
        "total_monthly": float(total_monthly.quantize(Decimal("0.01"))),
        "total_yearly": float(total_yearly.quantize(Decimal("0.01"))),
    }


@stats_router.get("/trend", response_model=TrendResponse)
async def get_trend(
    start_date: str = Query(...),
    end_date: str = Query(...),
    granularity: str = Query("month"),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """支出趋势（按 day/month/week/quarter 粒度切分）。"""
    if granularity not in ("day", "month", "week", "quarter"):
        raise AppError("VALIDATION_ERROR", "granularity 必须是 day/month/week/quarter", 422)
    if start_date > end_date:
        raise AppError("VALIDATION_ERROR", "开始日期不能大于结束日期", 400)

    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")

    # 生成时间段
    periods: list[tuple] = []
    current = start_dt

    if granularity == "day":
        while current <= end_dt:
            periods.append((current.strftime("%Y-%m-%d"), current.strftime("%Y-%m-%d"), current.strftime("%Y-%m-%d")))
            current += timedelta(days=1)

    elif granularity == "month":
        current = start_dt.replace(day=1)
        last_month_start = end_dt.replace(day=1)
        while current <= last_month_start:
            next_month = current.replace(day=28) + timedelta(days=4)
            period_end = next_month.replace(day=1) - timedelta(days=1)
            periods.append((current.strftime("%Y-%m-%d"), period_end.strftime("%Y-%m-%d"), current.strftime("%Y-%m")))
            current = next_month.replace(day=1)

    elif granularity == "week":
        first_monday = start_dt
        days_since = first_monday.weekday()
        if days_since != 0:
            first_monday = first_monday + timedelta(days=(7 - days_since))
        last_monday = end_dt
        days_since = last_monday.weekday()
        if days_since != 0:
            last_monday = last_monday - timedelta(days=days_since)
        current = first_monday
        while current <= last_monday:
            period_end = current + timedelta(days=6)
            label = f"{current.strftime('%m/%d')}-{period_end.strftime('%m/%d')}"
            periods.append((current.strftime("%Y-%m-%d"), period_end.strftime("%Y-%m-%d"), label))
            current += timedelta(days=7)

    elif granularity == "quarter":
        def get_quarter_start(dt):
            q = (dt.month - 1) // 3
            return dt.replace(month=q * 3 + 1, day=1)

        def get_quarter_end(dt):
            q = (dt.month - 1) // 3
            end_month = q * 3 + 3
            if end_month >= 12:
                return dt.replace(year=dt.year + 1, month=1, day=1) - timedelta(days=1)
            return dt.replace(month=end_month + 1, day=1) - timedelta(days=1)

        current = get_quarter_start(start_dt)
        last_q_start = get_quarter_start(end_dt)
        while current <= last_q_start:
            period_end = get_quarter_end(current)
            q_num = (current.month - 1) // 3 + 1
            label = f"{current.year}-Q{q_num}"
            periods.append((current.strftime("%Y-%m-%d"), period_end.strftime("%Y-%m-%d"), label))
            q_end_month = current.month + 2
            if q_end_month >= 12:
                current = current.replace(year=current.year + 1, month=1, day=1)
            else:
                current = current.replace(month=q_end_month + 1, day=1)

    subscriptions = await _load_subscriptions(db, start_date, end_date)

    trend_data = []
    for period_start, period_end, label in periods:
        category_details: dict[int, dict] = {}

        for sub in subscriptions:
            daily_rate = calculate_daily_rate(sub.price, sub.billing_cycle, sub.custom_days, sub.start_date)
            daily_rate_cny = convert_to_base(daily_rate, sub.currency)
            overlap = calculate_overlap_days(sub.start_date, sub.end_date, period_start, period_end)

            if overlap > 0:
                sub_spending = daily_rate_cny * Decimal(overlap)
                member = sub.member
                cat = member.category if member else None
                cat_name = cat.name if cat else "未分类"
                cat_color = cat.color if cat else "#999999"
                cat_id = member.category_id if member else 0

                if cat_id not in category_details:
                    category_details[cat_id] = {
                        "category_name": cat_name,
                        "category_color": cat_color,
                        "total": Decimal("0"),
                        "subscriptions": [],
                    }
                category_details[cat_id]["total"] += sub_spending
                category_details[cat_id]["subscriptions"].append({
                    "subscription_id": sub.id,
                    "member_name": member.name if member else "未知",
                    "level": sub.level,
                    "amount": float(sub_spending.quantize(Decimal("0.01"))),
                })

        details_list = []
        period_total = Decimal("0")
        for cat_id in sorted(category_details, key=lambda x: category_details[x]["total"], reverse=True):
            cat_data = category_details[cat_id]
            if cat_data["total"] > 0:
                details_list.append({
                    "category_id": cat_id,
                    "category_name": cat_data["category_name"],
                    "category_color": cat_data["category_color"],
                    "total": float(cat_data["total"].quantize(Decimal("0.01"))),
                    "subscriptions": sorted(cat_data["subscriptions"], key=lambda x: x["amount"], reverse=True),
                })
                period_total += cat_data["total"]

        trend_data.append({
            "date": label,
            "amount": float(period_total.quantize(Decimal("0.01"))),
            "details": details_list,
        })

    return {"trend": trend_data}
