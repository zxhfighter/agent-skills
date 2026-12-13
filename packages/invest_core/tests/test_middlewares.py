"""
core.middlewares 模块单元测试
"""

import pytest
import time
import threading
import sys
import os

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.middlewares import RateLimiter, CircuitBreaker, RetryHandler


class TestRateLimiter:
    """测试令牌桶限流器"""

    def test_initial_tokens(self):
        limiter = RateLimiter(rate=2.0)
        assert limiter.tokens == 2.0

    def test_acquire_token(self):
        limiter = RateLimiter(rate=2.0)
        result = limiter.acquire()
        assert result is True

    def test_rate_limiting(self):
        limiter = RateLimiter(rate=1.0)
        results = []
        for _ in range(5):
            results.append(limiter.acquire())
        assert results[0] is True
        assert results[1] is False

    def test_wait_and_acquire(self):
        limiter = RateLimiter(rate=2.0)
        limiter.tokens = 0
        start = time.time()
        thread = threading.Thread(target=limiter.wait_and_acquire)
        thread.start()
        thread.join(timeout=1.0)
        assert thread.is_alive() is False


class TestCircuitBreaker:
    """测试熔断器"""

    def test_initial_state(self):
        breaker = CircuitBreaker(threshold=3)
        assert breaker.state == CircuitBreaker.STATE_CLOSED

    def test_success_resets_failures(self):
        breaker = CircuitBreaker(threshold=3)
        breaker.record_failure()
        breaker.record_failure()
        breaker.record_success()
        assert breaker.failures == 0
        assert breaker.state == CircuitBreaker.STATE_CLOSED

    def test_threshold_opens_circuit(self):
        breaker = CircuitBreaker(threshold=3, timeout=60)
        breaker.record_failure()
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.state == CircuitBreaker.STATE_OPEN

    def test_can_execute_when_closed(self):
        breaker = CircuitBreaker(threshold=3)
        assert breaker.can_execute() is True

    def test_cannot_execute_when_open(self):
        breaker = CircuitBreaker(threshold=2, timeout=60)
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.can_execute() is False


class TestRetryHandler:
    """测试重试处理器"""

    def test_successful_execution(self):
        handler = RetryHandler(max_retries=3, base_delay=0.1)

        def success_func():
            return "success"

        result = handler.execute(success_func)
        assert result == "success"

    def test_retry_on_failure(self):
        handler = RetryHandler(max_retries=3, base_delay=0.1)
        attempts = []

        def fail_twice():
            attempts.append(1)
            if len(attempts) < 3:
                raise Exception("Temporary error")
            return "success"

        result = handler.execute(fail_twice)
        assert result == "success"
        assert len(attempts) == 3

    def test_max_retries_exceeded(self):
        handler = RetryHandler(max_retries=3, base_delay=0.1)

        def always_fail():
            raise Exception("Permanent error")

        with pytest.raises(Exception):
            handler.execute(always_fail)
