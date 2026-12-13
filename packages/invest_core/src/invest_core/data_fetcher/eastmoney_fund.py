"""
东方财富天天基金网数据接口
"""

import json
import logging
from typing import List, Dict, Any

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

from invest_core.config import settings
from invest_core.middlewares import RateLimiter, CircuitBreaker, RetryHandler

logger = logging.getLogger(__name__)


class EastmoneyFundClient:
    """东方财富天天基金网数据接口"""

    BASE_URL = "http://fundgz.1234567.com.cn/js/{}.js"

    def __init__(self):
        if not HAS_REQUESTS:
            raise ImportError("requests 库未安装，请运行 pip install requests")

        self.limiter = RateLimiter(settings.api.RATE_LIMIT_PER_SECOND)
        self.breaker = CircuitBreaker(settings.api.CIRCUIT_BREAKER_THRESHOLD)
        self.retry_handler = RetryHandler(
            max_retries=settings.api.EASTMONEY_MAX_RETRIES,
            base_delay=0.5,
        )
        self.session = requests.Session()

    def _request_text(self, url: str) -> str:
        if not self.breaker.can_execute():
            logger.warning("熔断器已打开，跳过请求: %s", url)
            return ""

        def _do_request():
            self.limiter.wait_and_acquire()
            response = self.session.get(url, timeout=settings.api.EASTMONEY_TIMEOUT)
            response.raise_for_status()
            self.breaker.record_success()
            return response.text

        try:
            return self.retry_handler.execute(_do_request)
        except Exception as e:
            self.breaker.record_failure()
            logger.error("请求最终失败: %s, 错误: %s", url, e)
            return ""

    def get_quotes(self, symbols: List[str]) -> List[Dict[str, Any]]:
        results = []
        for symbol in symbols:
            url = self.BASE_URL.format(symbol)
            text = self._request_text(url)

            if not text:
                continue

            if not (text.startswith("jsonpgz(") and text.endswith(");")):
                logger.warning("获取基金 %s 数据失败: %s", symbol, text)
                continue

            try:
                json_str = text[8:-2]
                data = json.loads(json_str)

                results.append({
                    "Market": "FUND",
                    "Symbol": data.get("fundcode"),
                    "Name": data.get("name"),
                    "PrevClose": float(data.get("dwjz", 0)) if data.get("dwjz") else None,
                    "Current": float(data.get("gsz", 0)) if data.get("gsz") else None,
                    "Open": None,
                    "ChangePercent": float(data.get("gszzl", 0)) if data.get("gszzl") else 0.0,
                    "UpdateTime": data.get("gztime"),
                })
            except (ValueError, json.JSONDecodeError) as e:
                logger.error("解析基金 %s 数据失败: %s", symbol, e)

        return results
