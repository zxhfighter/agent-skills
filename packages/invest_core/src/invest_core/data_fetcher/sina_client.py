"""
新浪财经数据客户端

实现新浪财经 API 的数据获取。
"""

from typing import Optional, Dict, Any, List
from datetime import datetime

from invest_core.data_fetcher.base_client import BaseClient
from invest_core.types import KlineResult, QuoteData
from invest_core.data_utils.symbol import format_symbol_for_sina, infer_market


class SinaClient(BaseClient):
    """新浪财经数据客户端"""

    BASE_URL = "https://hq.sinajs.cn"

    DEFAULT_HEADERS = {
        "Referer": "https://finance.sina.com.cn/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36"
    }

    def get_kline(
        self,
        symbol: str,
        market: str = "CN",
        period: str = "day",
        limit: int = 30,
        fq: str = "qfq"
    ) -> KlineResult:
        """
        获取 K 线数据

        Args:
            symbol: 股票代码
            market: 市场类型
            period: K 线周期
            limit: 数据条数
            fq: 复权类型

        Returns:
            KlineResult
        """
        if market.upper() == "AUTO":
            market = infer_market(symbol)

        sina_symbol = format_symbol_for_sina(symbol, market)
        url = f"{self.BASE_URL}/list={sina_symbol}"

        try:
            raw_data = self._request(url, headers=self.DEFAULT_HEADERS)

            if not raw_data:
                return KlineResult(
                    status="error",
                    error="请求失败: 无响应数据"
                )

            data = self._parse_kline_response(raw_data, sina_symbol, period)

            if not data:
                return KlineResult(
                    status="error",
                    error=f"未找到 {sina_symbol} 的数据"
                )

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
        period: str = "day"
    ) -> Optional[List[Dict[str, Any]]]:
        """解析新浪财经 K 线响应数据"""
        raise NotImplementedError(
            "新浪财经 K 线数据解析尚未实现，请使用 TencentClient 获取 K 线数据"
        )

    def get_quote(self, symbol: str, market: str = "CN") -> Optional[QuoteData]:
        """
        获取实时行情

        Args:
            symbol: 股票代码
            market: 市场类型

        Returns:
            QuoteData 或 None
        """
        if market.upper() == "AUTO":
            market = infer_market(symbol)

        sina_symbol = format_symbol_for_sina(symbol, market)
        url = f"{self.BASE_URL}/list={sina_symbol}"

        try:
            raw_text = self._request(url, headers=self.DEFAULT_HEADERS)

            if not raw_text:
                return None

            return self._parse_quote_response(raw_text, symbol)

        except Exception:
            return None

    def _parse_quote_response(self, raw_data: str, symbol: str) -> Optional[QuoteData]:
        """解析新浪实时行情响应"""
        try:
            import re
            match = re.search(r'="(.+)"', raw_data)
            if not match:
                return None

            parts = match.group(1).split(",")
            if len(parts) < 10:
                return None

            return QuoteData(
                symbol=symbol,
                name=parts[0],
                price=float(parts[1]) if parts[1] else 0.0,
                change_pct=float(parts[2]) if parts[2] else 0.0,
                volume=float(parts[3]) if parts[3] else 0.0,
                amount=float(parts[4]) if parts[4] else 0.0,
                timestamp=datetime.now()
            )

        except Exception:
            return None
