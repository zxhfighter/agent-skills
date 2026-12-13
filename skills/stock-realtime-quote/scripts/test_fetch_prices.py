#!/usr/bin/env python3

import json
import os
import sys
import unittest
from io import StringIO
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fetch_prices


class TestFetchPrices(unittest.TestCase):
    def test_build_symbol_requests_supports_auto_market(self):
        requests = fetch_prices.build_symbol_requests(["600519", "00700", "AAPL"], "AUTO")

        self.assertEqual(
            requests,
            [
                {"证券代码": "600519", "market": "CN", "证券名称": "600519"},
                {"证券代码": "00700", "market": "HK", "证券名称": "00700"},
                {"证券代码": "AAPL", "market": "US", "证券名称": "AAPL"},
            ],
        )

    @patch("fetch_prices.normalize_portfolio")
    @patch("fetch_prices.load_portfolio")
    @patch("fetch_prices.os.path.exists", return_value=True)
    def test_load_portfolio_requests_reuses_core_normalization(self, _mock_exists, mock_load_portfolio, mock_normalize_portfolio):
        mock_load_portfolio.return_value = {"holdings": []}
        mock_normalize_portfolio.return_value = [
            {"证券代码": "600519", "证券名称": "贵州茅台", "market": "CN"},
            {"证券代码": "AAPL", "证券名称": "苹果", "market": "US"},
        ]

        requests = fetch_prices.load_portfolio_requests("/tmp/portfolio.json")

        self.assertEqual(
            requests,
            [
                {"证券代码": "600519", "market": "CN", "证券名称": "贵州茅台"},
                {"证券代码": "AAPL", "market": "US", "证券名称": "苹果"},
            ],
        )
        mock_load_portfolio.assert_called_once_with("/tmp/portfolio.json")

    @patch("fetch_prices.fetch_quote_rows")
    @patch("fetch_prices.load_portfolio_requests")
    def test_main_json_output_keeps_mixed_markets(self, mock_load_portfolio_requests, mock_fetch_quote_rows):
        mock_load_portfolio_requests.return_value = [
            {"证券代码": "600519", "market": "CN", "证券名称": "贵州茅台"},
        ]
        mock_fetch_quote_rows.return_value = [
            {"Market": "CN", "Symbol": "600519", "Name": "贵州茅台", "Current": 1500.0},
            {"Market": "US", "Symbol": "AAPL", "Name": "Apple", "Current": 200.0},
        ]

        buffer = StringIO()
        with patch("sys.stdout", buffer):
            exit_code = fetch_prices.main(["AAPL", "--market", "AUTO", "--portfolio", "/tmp/p.json", "--json"])

        output = json.loads(buffer.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(output["schema_version"], "1.0")
        self.assertEqual(output["summary"]["row_count"], 2)
        self.assertEqual(output["summary"]["markets"], ["CN", "US"])
        self.assertEqual(output["records"][0]["Market"], "CN")
        self.assertEqual(output["records"][1]["Market"], "US")
        mock_fetch_quote_rows.assert_called_once_with(
            [
                {"证券代码": "600519", "market": "CN", "证券名称": "贵州茅台"},
                {"证券代码": "AAPL", "market": "US", "证券名称": "AAPL"},
            ]
        )

    @patch("fetch_prices.batch_get_quotes")
    def test_fetch_quote_rows_adds_error_row_when_quote_missing(self, mock_batch_get_quotes):
        mock_batch_get_quotes.return_value = {
            "600519": {"Market": "CN", "Symbol": "600519", "Name": "贵州茅台", "Current": 1500.0},
        }

        rows = fetch_prices.fetch_quote_rows(
            [
                {"证券代码": "600519", "market": "CN", "证券名称": "贵州茅台"},
                {"证券代码": "AAPL", "market": "US", "证券名称": "苹果"},
            ]
        )

        self.assertEqual(rows[0]["Current"], 1500.0)
        self.assertEqual(rows[1]["Market"], "US")
        self.assertEqual(rows[1]["error"], "未获取到行情数据")

    def test_build_quote_payload_returns_standard_contract(self):
        payload = fetch_prices.build_quote_payload(
            results=[
                {"Market": "CN", "Symbol": "600519", "Name": "贵州茅台", "Current": 1500.0},
                {"Market": "US", "Symbol": "AAPL", "Name": "Apple", "Current": 200.0, "error": "delayed"},
            ],
            symbols=["600519", "AAPL"],
            market="AUTO",
            portfolio=None,
            output_mode="default",
        )

        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["meta"]["market"], "AUTO")
        self.assertEqual(payload["summary"]["row_count"], 2)
        self.assertEqual(payload["summary"]["error_count"], 1)
        self.assertEqual(payload["summary"]["markets"], ["CN", "US"])
        self.assertEqual(payload["records"][0]["Current"], 1500.0)

    @patch("fetch_prices.fetch_quote_rows")
    def test_main_default_outputs_table_and_json_channel(self, mock_fetch_quote_rows):
        mock_fetch_quote_rows.return_value = [
            {"Market": "CN", "Symbol": "600519", "Name": "贵州茅台", "Current": 1500.0}
        ]

        buffer = StringIO()
        with redirect_stdout(buffer):
            exit_code = fetch_prices.main(["600519"])

        output = buffer.getvalue()
        terminal_output, json_output = output.split("## JSON", 1)
        payload = json.loads(json_output)

        self.assertEqual(exit_code, 0)
        self.assertIn("600519", terminal_output)
        self.assertIn("贵州茅台", terminal_output)
        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["records"][0]["Symbol"], "600519")

    @patch("fetch_prices.fetch_quote_rows")
    def test_main_json_only_outputs_standard_payload_without_table(self, mock_fetch_quote_rows):
        mock_fetch_quote_rows.return_value = [
            {"Market": "CN", "Symbol": "600519", "Name": "贵州茅台", "Current": 1500.0}
        ]

        buffer = StringIO()
        with redirect_stdout(buffer):
            exit_code = fetch_prices.main(["600519", "--json-only"])

        payload = json.loads(buffer.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(payload["meta"]["output_mode"], "json-only")
        self.assertEqual(payload["records"][0]["Symbol"], "600519")

    @patch("fetch_prices.fetch_quote_rows")
    def test_main_table_only_outputs_table_without_json_channel(self, mock_fetch_quote_rows):
        mock_fetch_quote_rows.return_value = [
            {"Market": "CN", "Symbol": "600519", "Name": "贵州茅台", "Current": 1500.0}
        ]

        buffer = StringIO()
        with redirect_stdout(buffer):
            exit_code = fetch_prices.main(["600519", "--table-only"])

        output = buffer.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("600519", output)
        self.assertNotIn("## JSON", output)

    def test_main_rejects_json_only_and_table_only_together(self):
        with self.assertRaises(SystemExit) as exc_info:
            fetch_prices.main(["600519", "--json-only", "--table-only"])

        self.assertEqual(exc_info.exception.code, 2)

    @patch("fetch_prices.fetch_quote_rows")
    def test_main_legacy_json_flag_matches_json_only(self, mock_fetch_quote_rows):
        mock_fetch_quote_rows.return_value = [
            {"Market": "CN", "Symbol": "600519", "Name": "贵州茅台", "Current": 1500.0}
        ]

        buffer = StringIO()
        with redirect_stdout(buffer):
            exit_code = fetch_prices.main(["600519", "--json"])

        payload = json.loads(buffer.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(payload["meta"]["output_mode"], "json-only")


if __name__ == "__main__":
    unittest.main()
