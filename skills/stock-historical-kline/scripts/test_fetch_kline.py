#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fetch_kline import (
    build_json_payload,
    format_symbol_for_tencent,
    fetch_kline_data,
    infer_market,
    main,
)


class TestFormatSymbolForTencent(unittest.TestCase):
    """测试股票代码格式化函数"""

    def test_cn_shanghai(self):
        self.assertEqual(format_symbol_for_tencent("600519", "CN"), "sh600519")

    def test_cn_shenzhen(self):
        self.assertEqual(format_symbol_for_tencent("000001", "CN"), "sz000001")

    def test_hk(self):
        self.assertEqual(format_symbol_for_tencent("00700", "HK"), "hk00700")

    def test_us(self):
        self.assertEqual(format_symbol_for_tencent("AAPL", "US"), "usAAPL")

    def test_symbol_strip(self):
        self.assertEqual(format_symbol_for_tencent("  600519  ", "CN"), "sh600519")


class TestInferMarket(unittest.TestCase):
    """测试市场推断函数"""

    def test_us_letters(self):
        self.assertEqual(infer_market("AAPL"), "US")
        self.assertEqual(infer_market("NVDA"), "US")

    def test_hk_5digits(self):
        self.assertEqual(infer_market("00700"), "HK")

    def test_cn_6digits(self):
        self.assertEqual(infer_market("600519"), "CN")

    def test_default_cn(self):
        self.assertEqual(infer_market("123"), "CN")


class TestFetchKlineData(unittest.TestCase):
    """测试 K 线数据获取函数"""

    @patch('fetch_kline.fetch_kline_dataframe')
    def test_success(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = pd.DataFrame([
            {"Date": "2024-01-02", "Open": 100.0, "Close": 102.0, "High": 103.0, "Low": 99.0, "Volume": 1000000},
            {"Date": "2024-01-03", "Open": 102.0, "Close": 104.0, "High": 105.0, "Low": 101.0, "Volume": 1100000},
            {"Date": "2024-01-04", "Open": 104.0, "Close": 103.0, "High": 106.0, "Low": 102.0, "Volume": 1200000},
        ])

        result = fetch_kline_data("600519", "CN", period="day", limit=30, use_cache=False)

        self.assertIsInstance(result, pd.DataFrame)
        self.assertIn('Date', result.columns)
        self.assertIn('Open', result.columns)
        self.assertIn('Close', result.columns)
        self.assertIn('High', result.columns)
        self.assertIn('Low', result.columns)
        self.assertIn('Volume', result.columns)
        self.assertEqual(len(result), 3)

    @patch('fetch_kline.fetch_kline_dataframe')
    def test_api_error(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = {"error": "Invalid symbol"}

        result = fetch_kline_data("INVALID", "CN", use_cache=False)

        self.assertIsInstance(result, dict)
        self.assertIn("error", result)

    @patch('fetch_kline.fetch_kline_dataframe')
    def test_network_error(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = {"error": "Connection error"}

        result = fetch_kline_data("600519", "CN", use_cache=False)

        self.assertIsInstance(result, dict)
        self.assertIn("error", result)

    @patch('fetch_kline.fetch_kline_dataframe')
    def test_limit_respects_limit(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = pd.DataFrame([
            {"Date": "2024-01-02", "Open": 100.0, "Close": 102.0, "High": 103.0, "Low": 99.0, "Volume": 1000000},
            {"Date": "2024-01-03", "Open": 102.0, "Close": 104.0, "High": 105.0, "Low": 101.0, "Volume": 1100000},
        ])

        result = fetch_kline_data("600519", "CN", limit=10, use_cache=False)

        self.assertIsInstance(result, pd.DataFrame)
        self.assertLessEqual(len(result), 10)

    @patch('fetch_kline.fetch_kline_dataframe')
    def test_no_data(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = {"error": "未获取到数据"}

        result = fetch_kline_data("600519", "CN", use_cache=False)

        self.assertIsInstance(result, dict)
        self.assertIn("error", result)

    @patch('fetch_kline.fetch_kline_dataframe')
    def test_empty_data(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = {"error": "未获取到数据"}

        result = fetch_kline_data("600519", "CN", use_cache=False)

        self.assertIsInstance(result, dict)
        self.assertIn("error", result)

    @patch('fetch_kline.fetch_kline_dataframe')
    def test_cache_hit_skips_request(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = pd.DataFrame([
            {"Date": "2024-01-02", "Open": 100.0, "Close": 102.0, "High": 103.0, "Low": 99.0, "Volume": 1000000}
        ])

        result = fetch_kline_data("600519", "CN", use_cache=True, cache_ttl=300)

        self.assertIsInstance(result, pd.DataFrame)
        self.assertEqual(len(result), 1)
        mock_fetch_kline_dataframe.assert_called_once()

    @patch('fetch_kline.fetch_kline_dataframe')
    def test_cache_miss_saves_result(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = pd.DataFrame([
            {"Date": "2024-01-02", "Open": 100.0, "Close": 102.0, "High": 103.0, "Low": 99.0, "Volume": 1000000}
        ])

        result = fetch_kline_data("600519", "CN", use_cache=True, cache_ttl=300)

        self.assertIsInstance(result, pd.DataFrame)
        mock_fetch_kline_dataframe.assert_called_once()

    @patch('fetch_kline.fetch_kline_dataframe')
    def test_empty_fq_is_preserved(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = pd.DataFrame([
            {"Date": "2024-01-02", "Open": 100.0, "Close": 102.0, "High": 103.0, "Low": 99.0, "Volume": 1000000}
        ])

        fetch_kline_data("600519", "CN", fq="", use_cache=False)

        mock_fetch_kline_dataframe.assert_called_once_with(
            "600519",
            market="CN",
            period="day",
            limit=30,
            fq="",
            use_cache=False,
            cache_ttl=None,
        )


class TestJsonOutputContract(unittest.TestCase):
    """测试标准 JSON 输出契约。"""

    def test_build_json_payload_returns_standard_contract(self):
        dataframe = pd.DataFrame([
            {"Date": "2024-01-02", "Open": 100.0, "Close": 102.0, "High": 103.0, "Low": 99.0, "Volume": 1000000},
            {"Date": "2024-01-03", "Open": 102.0, "Close": 104.0, "High": 105.0, "Low": 101.0, "Volume": 1100000},
        ])

        payload = build_json_payload(
            symbol="600519",
            market="AUTO",
            period="day",
            limit=30,
            fq="qfq",
            use_cache=True,
            cache_ttl=None,
            dataframe=dataframe,
        )

        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["meta"]["symbol"], "600519")
        self.assertEqual(payload["meta"]["requested_market"], "AUTO")
        self.assertEqual(payload["meta"]["resolved_market"], "CN")
        self.assertEqual(payload["summary"]["row_count"], 2)
        self.assertEqual(payload["summary"]["date_range"]["start"], "2024-01-02")
        self.assertEqual(payload["summary"]["date_range"]["end"], "2024-01-03")
        self.assertEqual(payload["records"][0]["Open"], 100.0)

    @patch("fetch_kline.fetch_kline_dataframe")
    def test_main_json_output_uses_standard_payload(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = pd.DataFrame([
            {"Date": "2024-01-02", "Open": 100.0, "Close": 102.0, "High": 103.0, "Low": 99.0, "Volume": 1000000}
        ])

        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = main(["600519", "--output", "json"])

        payload = json.loads(buffer.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["summary"]["row_count"], 1)
        self.assertEqual(payload["records"][0]["Close"], 102.0)

    @patch("fetch_kline.fetch_kline_dataframe")
    def test_main_json_output_keeps_error_and_meta(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = {"error": "Invalid symbol"}

        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = main(["INVALID", "--market", "US", "--output", "json", "--no-cache"])

        payload = json.loads(buffer.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["meta"]["symbol"], "INVALID")
        self.assertEqual(payload["meta"]["requested_market"], "US")
        self.assertFalse(payload["meta"]["use_cache"])
        self.assertEqual(payload["error"], "Invalid symbol")


if __name__ == "__main__":
    unittest.main()
