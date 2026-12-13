"""
数据获取模块

提供统一的数据客户端接口。
"""

from invest_core.data_fetcher.base_client import BaseClient
from invest_core.data_fetcher.tencent_client import TencentClient
from invest_core.data_fetcher.sina_client import SinaClient
from invest_core.data_fetcher.tencent_quote import TencentQuoteClient, get_market_indices, get_stock_quotes
from invest_core.data_fetcher.yfinance_client import YFinanceClient

__all__ = [
    "BaseClient",
    "TencentClient",
    "SinaClient",
    "YFinanceClient",
    "TencentQuoteClient",
    "get_market_indices",
    "get_stock_quotes",
]
