"""
限流与熔断机制

提供 RateLimiter、CircuitBreaker 等中间件保护免费数据源。
"""

import time
import threading
from typing import Optional


class RateLimiter:
    """令牌桶限流器"""

    def __init__(self, rate: float):
        self.rate = rate
        self.tokens = rate
        self.last_time = time.time()
        self.lock = threading.Lock()

    def acquire(self) -> bool:
        """尝试获取令牌"""
        with self.lock:
            now = time.time()
            self.tokens = min(self.rate, self.tokens + (now - self.last_time) * self.rate)
            self.last_time = now
            if self.tokens >= 1:
                self.tokens -= 1
                return True
            return False

    def wait_and_acquire(self) -> None:
        """阻塞等待获取令牌"""
        while not self.acquire():
            time.sleep(0.1)


class CircuitBreaker:
    """熔断器"""

    STATE_CLOSED = "closed"
    STATE_OPEN = "open"
    STATE_HALF_OPEN = "half-open"

    def __init__(self, threshold: int = 5, timeout: float = 60.0):
        self.threshold = threshold
        self.timeout = timeout
        self.failures = 0
        self.last_failure_time: Optional[float] = None
        self.state = self.STATE_CLOSED
        self.lock = threading.Lock()

    def record_success(self) -> None:
        """记录成功"""
        with self.lock:
            self.failures = 0
            self.state = self.STATE_CLOSED

    def record_failure(self) -> None:
        """记录失败"""
        with self.lock:
            self.failures += 1
            self.last_failure_time = time.time()
            if self.failures >= self.threshold:
                self.state = self.STATE_OPEN

    def can_execute(self) -> bool:
        """检查是否可以执行"""
        with self.lock:
            if self.state == self.STATE_CLOSED:
                return True

            if self.state == self.STATE_OPEN:
                if self.last_failure_time and (time.time() - self.last_failure_time) > self.timeout:
                    self.state = self.STATE_HALF_OPEN
                    return True
                return False

            return True

    def get_state(self) -> str:
        """获取当前状态"""
        return self.state


class RetryHandler:
    """重试处理器"""

    def __init__(self, max_retries: int = 3, base_delay: float = 0.5, max_delay: float = 10.0):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay

    def execute(self, func, *args, **kwargs):
        """执行带重试的函数"""
        last_exception = None
        for attempt in range(self.max_retries):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                if attempt < self.max_retries - 1:
                    delay = min(self.base_delay * (2 ** attempt), self.max_delay)
                    time.sleep(delay)
        raise last_exception
