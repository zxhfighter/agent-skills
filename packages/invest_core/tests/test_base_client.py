import pytest
import sys
import os
from unittest.mock import patch, MagicMock

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

import requests

from invest_core.data_fetcher.base_client import BaseClient
from invest_core.types import KlineResult, QuoteData
from invest_core.middlewares import RateLimiter, CircuitBreaker, RetryHandler


class ConcreteClient(BaseClient):

    def get_kline(self, symbol="600519", market="CN", period="day", limit=30, fq="qfq"):
        return KlineResult(status="success", data=[])

    def get_quote(self, symbol="600519", market="CN"):
        return QuoteData(symbol=symbol, price=1500.0, change_pct=0.0, volume=0.0, amount=0.0)


class TestBaseClientInit:

    def test_session_created(self):
        client = ConcreteClient()
        assert isinstance(client.session, requests.Session)

    def test_limiter_created(self):
        client = ConcreteClient()
        assert isinstance(client.limiter, RateLimiter)

    def test_breaker_created(self):
        client = ConcreteClient()
        assert isinstance(client.breaker, CircuitBreaker)

    def test_retry_handler_created(self):
        client = ConcreteClient()
        assert isinstance(client.retry_handler, RetryHandler)

    def test_custom_params(self):
        client = ConcreteClient(max_retries=5, retry_delay=1.0, timeout=20)
        assert client._max_retries == 5
        assert client._retry_delay == 1.0
        assert client._timeout == 20


class TestBaseClientRequest:

    def test_request_returns_json_on_success(self):
        client = ConcreteClient()
        mock_response = MagicMock()
        mock_response.json.return_value = {"code": 0, "data": {"600519": {}}}
        mock_response.raise_for_status = MagicMock()

        with patch.object(client.session, "get", return_value=mock_response):
            result = client._request("https://example.com/api", params={"symbol": "600519"})

        assert result == {"code": 0, "data": {"600519": {}}}

    def test_request_returns_none_when_breaker_open(self):
        client = ConcreteClient()
        client.breaker.state = CircuitBreaker.STATE_OPEN
        client.breaker.last_failure_time = None

        result = client._request("https://example.com/api")

        assert result is None

    def test_request_raises_on_http_error(self):
        client = ConcreteClient(max_retries=1, retry_delay=0.01)
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("500 Server Error")

        with patch.object(client.session, "get", return_value=mock_response):
            with pytest.raises(requests.exceptions.HTTPError):
                client._request("https://example.com/api")

    def test_request_calls_limiter(self):
        client = ConcreteClient()
        mock_response = MagicMock()
        mock_response.json.return_value = {"status": "ok"}
        mock_response.raise_for_status = MagicMock()

        with patch.object(client.session, "get", return_value=mock_response), \
             patch.object(client.limiter, "wait_and_acquire") as mock_limiter:
            client._request("https://example.com/api")
            mock_limiter.assert_called_once()


class TestParseKlineResponse:

    def test_raises_not_implemented(self):
        client = ConcreteClient()
        with pytest.raises(NotImplementedError):
            client._parse_kline_response({"data": {}}, "600519")
