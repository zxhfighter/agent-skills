from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


A_STOCK_HOLIDAYS_2026 = [
    datetime(2026, 1, 1), datetime(2026, 1, 2), datetime(2026, 1, 3),
    datetime(2026, 2, 15), datetime(2026, 2, 16), datetime(2026, 2, 17),
    datetime(2026, 2, 18), datetime(2026, 2, 19), datetime(2026, 2, 20),
    datetime(2026, 2, 21), datetime(2026, 2, 22), datetime(2026, 2, 23),
    datetime(2026, 4, 4), datetime(2026, 4, 5), datetime(2026, 4, 6),
    datetime(2026, 5, 1), datetime(2026, 5, 2), datetime(2026, 5, 3),
    datetime(2026, 5, 4), datetime(2026, 5, 5),
    datetime(2026, 6, 19), datetime(2026, 6, 20), datetime(2026, 6, 21),
    datetime(2026, 9, 25), datetime(2026, 9, 26), datetime(2026, 9, 27),
    datetime(2026, 10, 1), datetime(2026, 10, 2), datetime(2026, 10, 3),
    datetime(2026, 10, 4), datetime(2026, 10, 5), datetime(2026, 10, 6),
    datetime(2026, 10, 7),
]

# A股交易所从不在「调休上班的周末」开市。上交所《关于2026年部分节假日休市安排的通知》
# 把 1/4、2/14、2/28、9/20、10/10 全部列为「周末休市」——即国务院的调休上班日 ≠ 交易日。
# 历史 bug：曾把这份调休上班日名单当成交易日名单，导致长假前后对账日期错位
# （2026-10-12 会被算成 CN=2026-10-10）。
A_STOCK_WORKDAYS_ON_WEEKEND: list[datetime] = []

HK_STOCK_HOLIDAYS_2026 = [
    datetime(2026, 1, 1),
    datetime(2026, 2, 16),
    datetime(2026, 2, 17),
    datetime(2026, 2, 18),
    datetime(2026, 4, 3), # Good Friday
    datetime(2026, 4, 4), # Easter Saturday
    datetime(2026, 4, 6), # Easter Monday / Qingming Observation
    datetime(2026, 4, 7), # Day following Easter Monday
    datetime(2026, 5, 1),
    datetime(2026, 5, 23), # Buddha's Birthday Observation
    datetime(2026, 6, 19), # Tuen Ng Festival
    datetime(2026, 7, 1),
    datetime(2026, 9, 26), # Day following Mid-Autumn
    datetime(2026, 10, 1),
    datetime(2026, 10, 19), # Chung Yeung Festival Observation
    datetime(2026, 12, 25),
    datetime(2026, 12, 26),
]

US_STOCK_HOLIDAYS_2026 = [
    datetime(2026, 1, 1),
    datetime(2026, 1, 19),
    datetime(2026, 2, 16),
    datetime(2026, 4, 3),
    datetime(2026, 5, 25),
    datetime(2026, 6, 19),
    datetime(2026, 7, 3),
    datetime(2026, 9, 7),
    datetime(2026, 11, 26),
    datetime(2026, 12, 25),
]


def is_a_stock_trading_day(date: datetime) -> bool:
    if date in A_STOCK_HOLIDAYS_2026:
        return False
    if date in A_STOCK_WORKDAYS_ON_WEEKEND:
        return True
    if date.weekday() >= 5:
        return False
    return True


def is_hk_stock_trading_day(date: datetime) -> bool:
    if date in HK_STOCK_HOLIDAYS_2026:
        return False
    if date.weekday() >= 5:
        return False
    return True


def is_us_stock_trading_day(date: datetime) -> bool:
    if date in US_STOCK_HOLIDAYS_2026:
        return False
    if date.weekday() >= 5:
        return False
    return True


MARKET_CHECK_FUNCS = {
    "CN": is_a_stock_trading_day,
    "HK": is_hk_stock_trading_day,
    "US": is_us_stock_trading_day,
}

MARKET_NAMES = {
    "CN": "A股",
    "HK": "港股",
    "US": "美股",
}


def get_previous_trading_day(date: datetime, market: str) -> str | None:
    check_func = MARKET_CHECK_FUNCS.get(market)
    if not check_func:
        return None

    prev_date = date - timedelta(days=1)
    for _ in range(30):
        if check_func(prev_date):
            return prev_date.strftime("%Y-%m-%d")
        prev_date -= timedelta(days=1)
    return None


def _parse_date(date_str: str) -> datetime:
    if len(date_str) == 8:
        return datetime.strptime(date_str, "%Y%m%d")
    return datetime.strptime(date_str, "%Y-%m-%d")


def query_trading_calendar(date_str: str = None) -> dict:
    if date_str:
        try:
            date = _parse_date(date_str)
        except ValueError:
            return {"error": "日期格式错误，请使用 YYYY-MM-DD 或 YYYYMMDD"}
    else:
        date = datetime.now(ZoneInfo("Asia/Shanghai")).replace(tzinfo=None)
        date = date.replace(hour=0, minute=0, second=0, microsecond=0)

    date_fmt = date.strftime("%Y-%m-%d")
    markets = {}
    for code, check_func in MARKET_CHECK_FUNCS.items():
        markets[code] = {
            "name": MARKET_NAMES[code],
            "is_trading_day": check_func(date),
            "prev_trading_day": get_previous_trading_day(date, code),
        }

    return {"date": date_fmt, "markets": markets}
