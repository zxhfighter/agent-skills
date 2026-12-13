"""
腾讯财经通用行情客户端

提供大盘指数和个股行情的获取，支持重试、容错等机制。
"""

import time
import logging
from typing import Optional, Dict, List, Any
from datetime import datetime

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

from invest_core.config import settings
from invest_core.middlewares import RateLimiter, CircuitBreaker
from invest_core.data_utils.symbol import format_symbol_for_tencent, infer_market

logger = logging.getLogger(__name__)


class TencentQuoteError(Exception):
    """腾讯行情错误基类"""
    pass


class NetworkError(TencentQuoteError):
    """网络错误"""
    pass


class ParseError(TencentQuoteError):
    """解析错误"""
    pass


class TencentQuoteClient:
    """腾讯财经行情客户端"""

    BASE_URL = "http://qt.gtimg.cn"

    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://gu.qq.com/"
    }

    INDEX_MAP = {
        "sh000001": ("A股", "上证指数"),
        "sz399001": ("A股", "深证成指"),
        "sz399006": ("A股", "创业板指"),
        "hkHSI": ("港股", "恒生指数"),
        "hkHSCEI": ("港股", "恒生国企"),
        "hkHSTECH": ("港股", "恒生科技"),
        "usDJI": ("美股", "道琼斯"),
        "usIXIC": ("美股", "纳斯达克"),
        "usINX": ("美股", "标普500")
    }

    def __init__(self, max_retries: int = 3, timeout: int = 10):
        if not HAS_REQUESTS:
            raise ImportError("requests 库未安装")

        self.max_retries = max_retries
        self.timeout = timeout
        self.limiter = RateLimiter(settings.api.RATE_LIMIT_PER_SECOND)
        self.breaker = CircuitBreaker(settings.api.CIRCUIT_BREAKER_THRESHOLD)
        self.session = requests.Session()

    def _request(self, url: str, params: Optional[Dict] = None) -> Optional[str]:
        """
        发起请求（带重试、限流、熔断）

        Args:
            url: 请求 URL
            params: 查询参数

        Returns:
            响应文本，失败返回 None
        """
        if not self.breaker.can_execute():
            logger.warning("熔断器已打开，跳过请求")
            return None

        last_error = None
        for attempt in range(self.max_retries):
            try:
                self.limiter.wait_and_acquire()

                response = self.session.get(
                    url,
                    params=params,
                    headers=self.DEFAULT_HEADERS,
                    timeout=self.timeout,
                    verify=True
                )
                response.raise_for_status()

                self.breaker.record_success()
                return response.text

            except requests.exceptions.RequestException as e:
                last_error = e
                self.breaker.record_failure()

                if attempt < self.max_retries - 1:
                    delay = settings.api.TENCENT_RETRY_DELAY * (2 ** attempt)
                    logger.debug(f"请求失败，{delay}s 后重试: {e}")
                    time.sleep(delay)

        logger.error(f"请求最终失败: {last_error}")
        return None

    def get_indices(self) -> List[Dict[str, Any]]:
        """
        获取大盘指数行情

        Returns:
            指数数据列表
        """
        symbols = ",".join(self.INDEX_MAP.keys())
        url = f"{self.BASE_URL}?q={symbols}"

        text = self._request(url)
        if not text:
            return []

        return self._parse_indices(text)

    def _parse_indices(self, text: str) -> List[Dict[str, Any]]:
        """解析大盘指数数据"""
        results = []

        for line in text.strip().split(";"):
            if not line or '="' not in line:
                continue

            try:
                key_part, val_part = line.split('="')
                tencent_symbol = key_part.replace("v_", "").strip()

                market_cn, custom_name = self.INDEX_MAP.get(
                    tencent_symbol,
                    ("未知", "")
                )

                val_part = val_part.replace('"', '')
                items = val_part.split('~')

                if len(items) < 33:
                    continue

                current_price = float(items[3]) if items[3] else 0.0
                yesterday_close = float(items[4]) if items[4] else 0.0
                open_price = float(items[5]) if len(items) > 5 and items[5] else 0.0
                change_amount = float(items[31]) if items[31] else 0.0
                change_percent = float(items[32]) if items[32] else 0.0
                update_time = items[30] if len(items) > 30 else ""

                results.append({
                    "市场": market_cn,
                    "标识": tencent_symbol,
                    "指数名称": custom_name,
                    "最新价": current_price,
                    "涨跌额": change_amount,
                    "涨跌幅(%)": change_percent,
                    "今开": open_price,
                    "昨收": yesterday_close,
                    "更新时间": update_time
                })

            except (ValueError, IndexError) as e:
                logger.debug(f"解析指数失败: {e}")
                continue

        return results

    def get_quotes(self, symbols: List[str], market: str = "CN") -> List[Dict[str, Any]]:
        """
        获取个股行情

        Args:
            symbols: 股票代码列表
            market: 市场类型

        Returns:
            行情数据列表
        """
        if not symbols:
            return []

        query_items = []
        for sym in symbols:
            mkt = market
            if market.upper() == "AUTO":
                mkt = infer_market(sym)

            query_items.append({
                "market": mkt,
                "original_symbol": sym,
                "tencent_symbol": format_symbol_for_tencent(sym, mkt)
            })

        tencent_symbols = ",".join([item["tencent_symbol"] for item in query_items])
        url = f"{self.BASE_URL}?q={tencent_symbols}"

        text = self._request(url)
        if not text:
            return [{"error": "请求失败，无响应数据"}]

        return self._parse_quotes(text, query_items)

    def _parse_quotes(self, text: str, query_items: List[Dict]) -> List[Dict[str, Any]]:
        """解析个股行情数据"""
        results = []

        for line in text.strip().split(";"):
            line = line.strip()
            if not line or "=" not in line:
                continue

            try:
                parts = line.split("=")
                symbol_part = parts[0].replace("v_", "")
                data_str = parts[1].strip('"')

                if not data_str or data_str == "pv_none_1":
                    continue

                q_item = next(
                    (item for item in query_items if item["tencent_symbol"] == symbol_part),
                    None
                )
                if not q_item:
                    continue

                data = data_str.split("~")

                if len(data) < 4:
                    continue

                name = data[1]
                curr_price = data[3]
                prev_close = data[4] if len(data) > 4 else None
                open_price = data[5] if len(data) > 5 else None

                results.append({
                    "Market": q_item["market"],
                    "Symbol": q_item["original_symbol"],
                    "Name": name,
                    "PrevClose": float(prev_close) if prev_close and prev_close != '0' else 'N/A',
                    "Current": float(curr_price) if curr_price and curr_price != '0' else 'N/A',
                    "Open": float(open_price) if open_price and open_price != '0' else 'N/A'
                })

            except (ValueError, IndexError) as e:
                logger.debug(f"解析行情失败: {e}")
                continue

        return results


def get_market_indices() -> List[Dict[str, Any]]:
    """便捷函数：获取大盘指数"""
    client = TencentQuoteClient()
    return client.get_indices()


def get_stock_quotes(symbols: List[str], market: str = "CN") -> List[Dict[str, Any]]:
    """便捷函数：获取个股行情"""
    client = TencentQuoteClient()
    return client.get_quotes(symbols, market)
