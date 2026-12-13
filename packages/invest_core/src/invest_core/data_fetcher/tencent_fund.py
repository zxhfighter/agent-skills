"""
腾讯财经基金数据接口
"""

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


class TencentFundClient:
    """腾讯财经基金行情客户端"""

    BASE_URL = "http://qt.gtimg.cn/q=jj{}"

    def __init__(self):
        if not HAS_REQUESTS:
            raise ImportError("requests 库未安装，请运行 pip install requests")

        self.limiter = RateLimiter(settings.api.RATE_LIMIT_PER_SECOND)
        self.breaker = CircuitBreaker(settings.api.CIRCUIT_BREAKER_THRESHOLD)
        self.retry_handler = RetryHandler(
            max_retries=settings.api.TENCENT_MAX_RETRIES,
            base_delay=settings.api.TENCENT_RETRY_DELAY,
        )
        self.session = requests.Session()

    def _request_text(self, url: str) -> str:
        if not self.breaker.can_execute():
            logger.warning("熔断器已打开，跳过请求: %s", url)
            return ""

        def _do_request():
            self.limiter.wait_and_acquire()
            response = self.session.get(url, timeout=settings.api.TENCENT_TIMEOUT)
            response.raise_for_status()
            self.breaker.record_success()
            return response.content.decode("gbk")

        try:
            return self.retry_handler.execute(_do_request)
        except Exception as e:
            self.breaker.record_failure()
            logger.error("请求最终失败: %s, 错误: %s", url, e)
            return ""

    def get_quotes(self, symbols: List[str]) -> List[Dict[str, Any]]:
        results = []
        for symbol in symbols:
            code = symbol.strip()
            if not (len(code) == 6 and code.isdigit()):
                continue

            url = self.BASE_URL.format(code)
            text = self._request_text(url)

            if not text or '="' not in text:
                logger.warning("获取基金 %s 数据失败: %s", code, text)
                continue

            try:
                data_str = text.split('="')[1].strip('";')
                if not data_str:
                    continue

                data = data_str.split("~")
                if len(data) < 9:
                    continue

                # 字段映射 (jj 前缀格式):
                # 0: 代码, 1: 名称, 5: 单位净值, 6: 累计净值, 7: 日增长率, 8: 日期
                name = data[1]
                nav = float(data[5]) if data[5] else 0.0
                total_nav = float(data[6]) if data[6] else 0.0
                change_rate = float(data[7]) if data[7] else 0.0
                date = data[8]

                # 昨收 = 当前净值 / (1 + 增长率/100)
                prev_close = nav / (1 + change_rate / 100.0) if nav else 0.0

                results.append({
                    "Market": "FUND",
                    "Symbol": code,
                    "Name": name,
                    "PrevClose": round(prev_close, 4) if prev_close else None,
                    "Current": nav,
                    "Open": None,
                    "Change(%)": change_rate,
                    "UpdateTime": date,
                    "AccumulatedNAV": total_nav,
                })
            except (ValueError, IndexError) as e:
                logger.error("解析基金 %s 数据失败: %s", code, e)

        return results
