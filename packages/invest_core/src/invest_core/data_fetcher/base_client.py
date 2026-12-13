"""
数据客户端基类

定义数据获取的抽象接口和公共方法。
"""

import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

from invest_core.config import settings
from invest_core.types import KlineResult, QuoteData, Market, KlinePeriod
from invest_core.middlewares import RateLimiter, CircuitBreaker, RetryHandler

logger = logging.getLogger(__name__)


class BaseClient(ABC):
    """数据客户端基类"""

    def __init__(
        self,
        max_retries: int = None,
        retry_delay: float = None,
        timeout: int = None,
    ):
        if not HAS_REQUESTS:
            raise ImportError("requests 库未安装，请运行 pip install requests")

        self._max_retries = max_retries or settings.api.TENCENT_MAX_RETRIES
        self._retry_delay = retry_delay or settings.api.TENCENT_RETRY_DELAY
        self._timeout = timeout or settings.api.TENCENT_TIMEOUT

        self.limiter = RateLimiter(settings.api.RATE_LIMIT_PER_SECOND)
        self.breaker = CircuitBreaker(settings.api.CIRCUIT_BREAKER_THRESHOLD)
        self.retry_handler = RetryHandler(
            max_retries=self._max_retries,
            base_delay=self._retry_delay,
        )

        self.session = requests.Session()
        adapter = HTTPAdapter(
            max_retries=Retry(
                total=self._max_retries,
                backoff_factor=self._retry_delay,
                status_forcelist=[500, 502, 503, 504],
            )
        )
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    @abstractmethod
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
        pass

    def _request(
        self,
        url: str,
        params: Optional[Dict] = None,
        headers: Optional[Dict] = None,
        timeout: int = None,
    ) -> Optional[Dict]:
        """
        发起 HTTP 请求（带限流、熔断、重试）

        Args:
            url: 请求 URL
            params: 查询参数
            headers: 请求头
            timeout: 超时时间

        Returns:
            响应 JSON 数据
        """
        if not self.breaker.can_execute():
            logger.warning("熔断器已打开，跳过请求: %s", url)
            return None

        timeout = timeout or self._timeout

        def _do_request():
            self.limiter.wait_and_acquire()
            response = self.session.get(
                url,
                params=params,
                headers=headers,
                timeout=timeout,
                verify=True,
            )
            response.raise_for_status()
            self.breaker.record_success()
            return response.json()

        try:
            return self.retry_handler.execute(_do_request)
        except requests.exceptions.RequestException as e:
            self.breaker.record_failure()
            logger.error("请求最终失败: %s, 错误: %s", url, e)
            raise

    def _parse_kline_response(
        self,
        raw_data: Dict,
        symbol: str,
        period: str = "day",
        fq: str = "qfq"
    ) -> Optional[List[Dict[str, Any]]]:
        """
        解析 K 线响应数据（子类需要实现具体解析逻辑）

        Args:
            raw_data: 原始响应数据
            symbol: 股票代码
            period: K 线周期
            fq: 复权类型

        Returns:
            解析后的 K 线数据列表
        """
        raise NotImplementedError("子类必须实现 _parse_kline_response 方法")
