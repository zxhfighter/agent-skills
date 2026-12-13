"""
core.data_fetcher.tencent_fund 模块单元测试
"""

import pytest
import sys
import os
from unittest.mock import patch, MagicMock

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_fetcher.tencent_fund import TencentFundClient


class TestTencentFundGetQuotes:
    """测试腾讯基金行情获取"""

    @patch.object(TencentFundClient, "_request_text")
    def test_get_quotes_with_portfolio_funds(self, mock_request_text):
        mock_request_text.side_effect = [
            'v_jj003095="003095~中欧医疗健康混合A~0.0000~0.0000~~1.8824~2.1204~0.7277~2026-04-02~";\n',
            'v_jj006308="006308~汇添富全球消费行业混合(QDII)A~0.0000~0.0000~~2.3375~2.3375~0.4987~2026-04-01~";\n',
        ]

        client = TencentFundClient()
        results = client.get_quotes(["003095", "006308"])

        assert len(results) == 2

        assert results[0]["Symbol"] == "003095"
        assert results[0]["Name"] == "中欧医疗健康混合A"
        assert results[0]["Current"] == 1.8824
        assert results[0]["AccumulatedNAV"] == 2.1204
        assert results[0]["Change(%)"] == 0.7277
        assert results[0]["UpdateTime"] == "2026-04-02"
        assert results[0]["Market"] == "FUND"

        assert results[1]["Symbol"] == "006308"
        assert results[1]["Name"] == "汇添富全球消费行业混合(QDII)A"
        assert results[1]["Current"] == 2.3375
        assert results[1]["Change(%)"] == 0.4987

    @patch.object(TencentFundClient, "_request_text")
    def test_invalid_code_is_skipped(self, mock_request_text):
        client = TencentFundClient()
        results = client.get_quotes(["12345", "AAPL", "00700", "0030"])

        assert len(results) == 0
        mock_request_text.assert_not_called()

    @patch.object(TencentFundClient, "_request_text")
    def test_empty_response(self, mock_request_text):
        mock_request_text.return_value = ""

        client = TencentFundClient()
        results = client.get_quotes(["003095"])

        assert len(results) == 0

    @patch.object(TencentFundClient, "_request_text")
    def test_response_without_equal_sign(self, mock_request_text):
        mock_request_text.return_value = "invalid response data"

        client = TencentFundClient()
        results = client.get_quotes(["003095"])

        assert len(results) == 0

    @patch.object(TencentFundClient, "_request_text")
    def test_response_with_insufficient_fields(self, mock_request_text):
        mock_request_text.return_value = 'v_jj003095="003095~中欧医疗~only~few~fields"'

        client = TencentFundClient()
        results = client.get_quotes(["003095"])

        assert len(results) == 0

    @patch.object(TencentFundClient, "_request_text")
    def test_prev_close_calculation(self, mock_request_text):
        mock_request_text.return_value = \
            'v_jj003095="003095~中欧医疗健康混合A~0.0000~0.0000~~1.8824~2.1204~0.7277~2026-04-02~";\n'

        client = TencentFundClient()
        results = client.get_quotes(["003095"])

        assert len(results) == 1
        expected_prev = round(1.8824 / (1 + 0.7277 / 100.0), 4)
        assert results[0]["PrevClose"] == expected_prev
