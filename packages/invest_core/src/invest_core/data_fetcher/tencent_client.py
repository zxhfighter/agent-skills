"""
腾讯财经数据客户端

实现腾讯财经 API 的数据获取。
"""

from datetime import datetime, time
from zoneinfo import ZoneInfo
from typing import Optional, Dict, Any, List

from invest_core.cache import load_json, save_json
from invest_core.config import settings
from invest_core.data_fetcher.base_client import BaseClient
from invest_core.types import KlineResult
from invest_core.data_utils.symbol import format_symbol_for_tencent, infer_market
from invest_core.trading_calendar import (
    is_a_stock_trading_day,
    is_hk_stock_trading_day,
    is_us_stock_trading_day,
)


class TencentClient(BaseClient):
    """腾讯财经数据客户端"""

    BASE_URL = "https://web.ifzq.gtimg.cn"
    MARKET_TIMEZONES = {
        "CN": "Asia/Shanghai",
        "HK": "Asia/Hong_Kong",
        "US": "America/New_York",
    }
    MARKET_TRADING_DAY_CHECKERS = {
        "CN": is_a_stock_trading_day,
        "HK": is_hk_stock_trading_day,
        "US": is_us_stock_trading_day,
    }
    MARKET_TRADING_HOURS = {
        "CN": (time(9, 30), time(15, 0)),
        "HK": (time(9, 30), time(16, 0)),
        "US": (time(9, 30), time(16, 0)),
    }

    DEFAULT_HEADERS = {
        "Referer": "https://gu.qq.com/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36"
    }

    @staticmethod
    def build_cache_key(symbol: str, market: str, period: str, limit: int, fq: str) -> str:
        return f"{symbol.strip().upper()}|{market.upper()}|{period}|{limit}|{fq}"

    def _get_market_now(self, market: str) -> datetime:
        timezone = ZoneInfo(self.MARKET_TIMEZONES.get(market, "Asia/Shanghai"))
        return datetime.now(timezone).replace(tzinfo=None)

    def _is_trading_day(self, market: str, now: datetime) -> bool:
        checker = self.MARKET_TRADING_DAY_CHECKERS.get(market)
        if checker is None:
            return False
        current_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return checker(current_date)

    def _is_trading_session_open(self, market: str, now: datetime) -> bool:
        trading_hours = self.MARKET_TRADING_HOURS.get(market)
        if trading_hours is None:
            return False
        session_start, session_end = trading_hours
        current_time = now.time()
        return session_start <= current_time <= session_end

    def _resolve_cache_ttl(
        self,
        market: str,
        period: str,
        cache_ttl: Optional[int] = None,
        now: Optional[datetime] = None,
    ) -> int:
        if cache_ttl is not None:
            return max(int(cache_ttl), 0)

        period = period.lower()
        if period == "week":
            return settings.api.KLINE_TTL_WEEK_SECONDS
        if period == "month":
            return settings.api.KLINE_TTL_MONTH_SECONDS
        if period != "day":
            return settings.api.CACHE_TTL_SECONDS

        now = now or self._get_market_now(market)
        if not self._is_trading_day(market, now):
            return settings.api.KLINE_TTL_NON_TRADING_SECONDS
        if self._is_trading_session_open(market, now):
            return settings.api.KLINE_TTL_INTRADAY_SECONDS
        return settings.api.KLINE_TTL_POST_CLOSE_SECONDS

    def get_kline(
        self,
        symbol: str,
        market: str = "CN",
        period: str = "day",
        limit: int = 30,
        fq: str = "qfq",
        use_cache: bool = True,
        cache_ttl: Optional[int] = None
    ) -> KlineResult:
        """
        获取 K 线数据

        Args:
            symbol: 股票代码
            market: 市场类型
            period: K 线周期 (day/week/month)
            limit: 数据条数
            fq: 复权类型 (qfq/hfq/空字符串)

        Returns:
            KlineResult
        """
        if market.upper() == "AUTO":
            market = infer_market(symbol)
        else:
            market = market.upper()

        cache_ttl = self._resolve_cache_ttl(market, period, cache_ttl)
        cache_key = self.build_cache_key(symbol, market, period, limit, fq)

        if use_cache and cache_ttl > 0:
            cached_data = load_json("historical_kline", cache_key, cache_ttl)
            if cached_data:
                return KlineResult(
                    status="success",
                    data=cached_data,
                    message=f"命中缓存，返回 {symbol} K线数据 {len(cached_data)} 条"
                )

        tencent_symbol = format_symbol_for_tencent(symbol, market)
        url = f"{self.BASE_URL}/appstock/app/fqkline/get"

        params = {
            "param": f"{tencent_symbol},{period},,,{limit},{fq}"
        }

        try:
            raw_data = self._request(url, params=params, headers=self.DEFAULT_HEADERS)

            if not raw_data:
                return KlineResult(
                    status="error",
                    error="请求失败: 无响应数据"
                )

            if raw_data.get("code") != 0:
                return KlineResult(
                    status="error",
                    error=f"接口返回异常: {raw_data.get('msg')}"
                )

            data = self._parse_kline_response(raw_data, tencent_symbol, period, fq)

            if not data:
                return KlineResult(
                    status="error",
                    error=f"未找到 {tencent_symbol} 的 {period} 周期数据"
                )

            if use_cache and cache_ttl > 0:
                save_json("historical_kline", cache_key, data)

            return KlineResult(
                status="success",
                data=data,
                message=f"成功获取 {symbol} K线数据 {len(data)} 条"
            )

        except Exception as e:
            return KlineResult(
                status="error",
                error=f"获取K线数据失败: {str(e)}"
            )

    def _parse_kline_response(
        self,
        raw_data: Dict,
        symbol: str,
        period: str = "day",
        fq: str = "qfq"
    ) -> Optional[List[Dict[str, Any]]]:
        """解析腾讯财经 K 线响应数据"""
        stock_data = raw_data.get("data", {}).get(symbol, {})

        fq_key = f"{fq}{period}"
        raw_key = period

        kline_list = stock_data.get(fq_key)
        if not kline_list:
            kline_list = stock_data.get(raw_key)

        if not kline_list:
            return None

        parsed_data = []
        for item in kline_list:
            if len(item) >= 6:
                parsed_data.append({
                    "Date": item[0],
                    "Open": float(item[1]),
                    "Close": float(item[2]),
                    "High": float(item[3]),
                    "Low": float(item[4]),
                    "Volume": float(item[5]) if len(item) > 5 else 0.0
                })

        return parsed_data
