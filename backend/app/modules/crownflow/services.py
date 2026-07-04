"""CrownFlow 业务计算服务。

从 CrownFlow 1:1 移植，纯计算函数无 DB 交互。
包括：汇率换算、计费周期天数、日均支出、日期重叠天数。
"""

from calendar import monthrange
from datetime import datetime
from decimal import Decimal

EXCHANGE_RATES: dict[str, float] = {
    "CNY": 1.0,
    "USD": 7.0,
    "EUR": 10.0,
    "GBP": 9.0,
    "JPY": 0.05,
}

BASE_CURRENCY = "CNY"

CURRENCY_SYMBOLS: dict[str, str] = {
    "CNY": "¥",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "JPY": "¥",
}


def get_billing_cycle_days(billing_cycle: str, custom_days: int | None, start_date: str) -> int:
    """根据计费周期和开始日期计算总天数。

    monthly 按该月实际天数，quarterly 固定 90，yearly 按闰年判断，custom 用自定义天数。
    """
    if billing_cycle == "monthly":
        year, month = map(int, start_date.split("-")[:2])
        return monthrange(year, month)[1]
    elif billing_cycle == "quarterly":
        return 90
    elif billing_cycle == "yearly":
        year = int(start_date[:4])
        return 366 if (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0) else 365
    elif billing_cycle == "custom":
        return custom_days or 30
    return 30


def calculate_daily_rate(price: Decimal | float | int, billing_cycle: str, custom_days: int | None, start_date: str) -> Decimal:
    """计算日均支出 = 价格 / 计费周期天数。"""
    days = get_billing_cycle_days(billing_cycle, custom_days, start_date)
    return Decimal(str(price)) / Decimal(days)


def convert_to_base(amount: Decimal | float | int | str, from_currency: str) -> Decimal:
    """将金额转换为基准货币（CNY）。

    已是基准货币则直接返回；不在汇率表中也直接返回（不转换）。
    """
    if from_currency == BASE_CURRENCY:
        return Decimal(str(amount))

    rate = EXCHANGE_RATES.get(from_currency)
    if rate is None:
        return Decimal(str(amount))

    return Decimal(str(amount)) * Decimal(str(rate))


def calculate_overlap_days(sub_start: str, sub_end: str, query_start: str, query_end: str) -> int:
    """计算订阅日期范围与查询日期范围的重叠天数（闭区间，含首尾）。

    所有参数均为 YYYY-MM-DD 格式字符串。
    """
    start = max(sub_start, query_start)
    end = min(sub_end, query_end)
    if start > end:
        return 0
    start_dt = datetime.strptime(start, "%Y-%m-%d")
    end_dt = datetime.strptime(end, "%Y-%m-%d")
    return (end_dt - start_dt).days + 1
