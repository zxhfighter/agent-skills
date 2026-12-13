"""
core.data_fetcher.sina_client 模块单元测试
"""

import pytest
import sys
import os
from unittest.mock import patch, MagicMock

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_fetcher.sina_client import SinaClient
from invest_core.types import QuoteData, KlineResult


class TestSinaClientGetQuote:
    """测试新浪客户端实时行情获取"""

    @patch.object(SinaClient, "_request")
    def test_get_quote_with_valid_data(self, mock_request):
        mock_request.return_value = (
            'var hq_str_sh600519="贵州茅台,1500.0,2.5,1000000,1500000000,'
            '1490.0,1510.0,1480.0,1520.0,1000000,extra_field";'
        )

        client = SinaClient()
        result = client.get_quote("600519", market="CN")

        assert result is not None
        assert isinstance(result, QuoteData)
        assert result.symbol == "600519"
        assert result.name == "贵州茅台"
        assert result.price == 1500.0
        assert result.change_pct == 2.5
        assert result.volume == 1000000.0
        assert result.amount == 1500000000.0

    @patch.object(SinaClient, "_request")
    def test_get_quote_empty_response(self, mock_request):
        mock_request.return_value = None

        client = SinaClient()
        result = client.get_quote("600519", market="CN")

        assert result is None

    @patch.object(SinaClient, "_request")
    def test_get_quote_request_exception(self, mock_request):
        mock_request.side_effect = Exception("网络超时")

        client = SinaClient()
        result = client.get_quote("600519", market="CN")

        assert result is None


class TestSinaClientParseQuoteResponse:
    """测试新浪行情响应解析"""

    def test_parse_valid_data(self):
        raw_data = (
            'var hq_str_sh600519="贵州茅台,1500.0,2.5,1000000,1500000000,'
            '1490.0,1510.0,1480.0,1520.0,1000000,extra_field";'
        )

        client = SinaClient()
        result = client._parse_quote_response(raw_data, "600519")

        assert result is not None
        assert result.symbol == "600519"
        assert result.name == "贵州茅台"
        assert result.price == 1500.0
        assert result.change_pct == 2.5
        assert result.volume == 1000000.0
        assert result.amount == 1500000000.0
        assert result.timestamp is not None

    def test_parse_invalid_data_no_equal_quote(self):
        raw_data = "invalid data without equal and quote"

        client = SinaClient()
        result = client._parse_quote_response(raw_data, "600519")

        assert result is None

    def test_parse_insufficient_fields(self):
        raw_data = '="贵州茅台,1500.0,2.5"'

        client = SinaClient()
        result = client._parse_quote_response(raw_data, "600519")

        assert result is None

    def test_parse_empty_string(self):
        raw_data = '=""'

        client = SinaClient()
        result = client._parse_quote_response(raw_data, "600519")

        assert result is None


class TestSinaClientGetKline:
    """测试新浪客户端K线获取"""

    @patch.object(SinaClient, "_request")
    def test_get_kline_raises_not_implemented(self, mock_request):
        mock_request.return_value = {"some": "data"}

        client = SinaClient()
        result = client.get_kline("600519", market="CN")

        assert result.status == "error"
        assert "获取K线数据失败" in result.error
