"""
股票技能核心层

提供统一的数据获取、数据加工、数据输出能力。
"""

from invest_core.config import settings
from invest_core.indicator_pipeline import (
    DEFAULT_INDICATORS,
    build_indicator_dataframe,
    calculate_required_fetch_limit,
    fetch_indicator_dataframe,
)
from invest_core.kline_chart_service import generate_kline_chart_html, write_kline_chart_html
from invest_core.kline_service import fetch_kline_dataframe
from invest_core.sector_service import fetch_top_bottom_sectors, fetch_top_sectors
from invest_core.trading_calendar import (
    get_previous_trading_day,
    is_a_stock_trading_day,
    is_hk_stock_trading_day,
    is_us_stock_trading_day,
    query_trading_calendar,
)
from invest_core.types import KlineData, QuoteData, SkillResult, KlineResult, Market, KlinePeriod

__all__ = [
    "settings",
    "DEFAULT_INDICATORS",
    "build_indicator_dataframe",
    "calculate_required_fetch_limit",
    "fetch_indicator_dataframe",
    "generate_kline_chart_html",
    "fetch_kline_dataframe",
    "fetch_top_bottom_sectors",
    "fetch_top_sectors",
    "write_kline_chart_html",
    "is_a_stock_trading_day",
    "is_hk_stock_trading_day",
    "is_us_stock_trading_day",
    "get_previous_trading_day",
    "query_trading_calendar",
    "KlineData",
    "QuoteData", 
    "SkillResult",
    "KlineResult",
    "Market",
    "KlinePeriod",
]
