"""
Yahoo Finance K 线数据客户端

基于 yfinance 库获取美股历史 K 线数据，作为腾讯财经接口的备用数据源。
"""

import logging
import os
from typing import Optional, List, Dict, Any

from invest_core.cache import load_json, save_json
from invest_core.config import settings
from invest_core.types import KlineResult

logger = logging.getLogger(__name__)

# yfinance 周期映射：本项目的 day/week/month → yfinance interval
_PERIOD_MAP = {
    "day": "1d",
    "week": "1wk",
    "month": "1mo",
}

# limit → yfinance period（时间跨度）的估算映射
_LIMIT_TO_PERIOD = {
    30: "3mo",
    60: "6mo",
    120: "1y",
    250: "2y",
    500: "5y",
}


def _estimate_yf_period(limit: int) -> str:
    """根据 limit 估算需要的 yfinance 时间跨度"""
    for threshold, period in sorted(_LIMIT_TO_PERIOD.items()):
        if limit <= threshold:
            return period
    return "max"


class YFinanceClient:
    """Yahoo Finance K 线客户端"""

    def __init__(self):
        try:
            import yfinance
            from curl_cffi import requests as curl_requests
            self._yf = yfinance
            # 使用 curl_cffi 模拟 Chrome 浏览器绕过限流
            # 从环境变量读取代理配置
            http_proxy = os.environ.get('http_proxy') or os.environ.get('HTTP_PROXY')
            https_proxy = os.environ.get('https_proxy') or os.environ.get('HTTPS_PROXY')
            proxy = http_proxy or https_proxy or 'http://127.0.0.1:7890'
            if proxy:
                proxies = {"http": proxy, "https": proxy}
                self._session = curl_requests.Session(impersonate="chrome", proxies=proxies)
            else:
                self._session = curl_requests.Session(impersonate="chrome")
        except ImportError:
            raise ImportError("yfinance 或 curl_cffi 库未安装，请运行 uv add yfinance curl_cffi")

    @staticmethod
    def build_cache_key(symbol: str, market: str, period: str, limit: int, fq: str) -> str:
        return f"yf_{symbol}_{market}_{period}_{limit}_{fq}"

    def get_kline(
        self,
        symbol: str,
        market: str = "US",
        period: str = "day",
        limit: int = 30,
        fq: str = "qfq",
        use_cache: bool = True,
        cache_ttl: Optional[int] = None,
    ) -> KlineResult:
        """
        通过 yfinance 获取 K 线数据

        Args:
            symbol: 股票代码（如 NFLX, AAPL）
            market: 市场类型（主要用于缓存 key）
            period: K 线周期 (day/week/month)
            limit: 数据条数
            fq: 复权类型（yfinance 默认返回调整后价格）
            use_cache: 是否使用缓存
            cache_ttl: 缓存 TTL（秒）

        Returns:
            KlineResult
        """
        cache_ttl = cache_ttl or settings.api.CACHE_TTL_SECONDS
        cache_key = self.build_cache_key(symbol, market, period, limit, fq)

        if use_cache and cache_ttl > 0:
            cached_data = load_json("historical_kline", cache_key, cache_ttl)
            if cached_data:
                return KlineResult(
                    status="success",
                    data=cached_data,
                    message=f"[yfinance] 命中缓存，返回 {symbol} K线数据 {len(cached_data)} 条"
                )

        try:
            ticker = self._yf.Ticker(symbol, session=self._session)
            yf_interval = _PERIOD_MAP.get(period, "1d")
            yf_period = _estimate_yf_period(limit)

            df = ticker.history(period=yf_period, interval=yf_interval)

            if df is None or df.empty:
                return KlineResult(
                    status="error",
                    error=f"[yfinance] 未获取到 {symbol} 的 {period} 周期数据"
                )

            # 转换为标准格式
            data = self._parse_dataframe(df)

            if not data:
                return KlineResult(
                    status="error",
                    error=f"[yfinance] 解析 {symbol} 数据失败"
                )

            # 截取最后 limit 条
            if len(data) > limit:
                data = data[-limit:]

            if use_cache and cache_ttl > 0:
                save_json("historical_kline", cache_key, data)

            return KlineResult(
                status="success",
                data=data,
                message=f"[yfinance] 成功获取 {symbol} K线数据 {len(data)} 条"
            )

        except Exception as e:
            logger.error("[yfinance] 获取K线数据失败: %s, 错误: %s", symbol, e)
            return KlineResult(
                status="error",
                error=f"[yfinance] 获取K线数据失败: {str(e)}"
            )

    @staticmethod
    def _parse_dataframe(df) -> List[Dict[str, Any]]:
        """将 yfinance 返回的 DataFrame 转换为标准 KlineData 格式"""
        records = []
        for idx, row in df.iterrows():
            date_str = idx.strftime("%Y-%m-%d")
            records.append({
                "Date": date_str,
                "Open": round(float(row["Open"]), 2),
                "Close": round(float(row["Close"]), 2),
                "High": round(float(row["High"]), 2),
                "Low": round(float(row["Low"]), 2),
                "Volume": float(row["Volume"]),
            })
        return records
