"""
core.data_fetcher.eastmoney_fund 模块单元测试
"""

import pytest
import sys
import os
from unittest.mock import patch, MagicMock

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_fetcher.eastmoney_fund import EastmoneyFundClient


class TestEastmoneyFundGetQuotes:
    """测试东方财富基金行情获取"""

    @patch.object(EastmoneyFundClient, "_request_text")
    def test_get_quotes_returns_parsed_data(self, mock_request_text):
        mock_request_text.return_value = (
            'jsonpgz({"fundcode":"003095","name":"中欧医疗健康混合A",'
            '"jzrq":"2026-04-02","dwjz":"1.8824","gsz":"1.8341",'
            '"gszzl":"-2.57","gztime":"2026-04-03 13:02"});'
        )

        client = EastmoneyFundClient()
        results = client.get_quotes(["003095"])

        assert len(results) == 1
        assert results[0]["Symbol"] == "003095"
        assert results[0]["Name"] == "中欧医疗健康混合A"
        assert results[0]["PrevClose"] == 1.8824
        assert results[0]["Current"] == 1.8341
        assert results[0]["ChangePercent"] == -2.57
        assert results[0]["UpdateTime"] == "2026-04-03 13:02"
        assert results[0]["Market"] == "FUND"
        assert results[0]["Open"] is None

    @patch.object(EastmoneyFundClient, "_request_text")
    def test_get_quotes_multiple_funds(self, mock_request_text):
        mock_request_text.side_effect = [
            'jsonpgz({"fundcode":"003095","name":"中欧医疗健康混合A",'
            '"jzrq":"2026-04-02","dwjz":"1.8824","gsz":"1.8341",'
            '"gszzl":"-2.57","gztime":"2026-04-03 13:02"});',
            'jsonpgz({"fundcode":"006308","name":"汇添富全球消费混合(QDII)人民币A",'
            '"jzrq":"2026-04-01","dwjz":"2.3375","gsz":"2.3361",'
            '"gszzl":"-0.06","gztime":"2026-04-03 04:00"});',
        ]

        client = EastmoneyFundClient()
        results = client.get_quotes(["003095", "006308"])

        assert len(results) == 2
        assert results[0]["Symbol"] == "003095"
        assert results[1]["Symbol"] == "006308"
        assert results[1]["Name"] == "汇添富全球消费混合(QDII)人民币A"
        assert results[1]["PrevClose"] == 2.3375
        assert results[1]["Current"] == 2.3361

    @patch.object(EastmoneyFundClient, "_request_text")
    def test_invalid_response_format(self, mock_request_text):
        mock_request_text.return_value = "this is not jsonpgz format"

        client = EastmoneyFundClient()
        results = client.get_quotes(["003095"])

        assert len(results) == 0

    @patch.object(EastmoneyFundClient, "_request_text")
    def test_invalid_json_inside_jsonpgz(self, mock_request_text):
        mock_request_text.return_value = "jsonpgz({invalid json});"

        client = EastmoneyFundClient()
        results = client.get_quotes(["003095"])

        assert len(results) == 0

    @patch.object(EastmoneyFundClient, "_request_text")
    def test_empty_response(self, mock_request_text):
        mock_request_text.return_value = ""

        client = EastmoneyFundClient()
        results = client.get_quotes(["003095"])

        assert len(results) == 0

    @patch.object(EastmoneyFundClient, "_request_text")
    def test_missing_fields_uses_defaults(self, mock_request_text):
        mock_request_text.return_value = (
            'jsonpgz({"fundcode":"005827","name":"易方达蓝筹精选混合"});'
        )

        client = EastmoneyFundClient()
        results = client.get_quotes(["005827"])

        assert len(results) == 1
        assert results[0]["Symbol"] == "005827"
        assert results[0]["PrevClose"] is None
        assert results[0]["Current"] is None
        assert results[0]["ChangePercent"] == 0.0
