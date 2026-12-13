#!/usr/bin/env python3

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import render_kline


def build_df():
    return pd.DataFrame(
        [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0},
            {"Date": "2024-01-02", "Open": 11.0, "Close": 12.0, "High": 13.0, "Low": 10.0, "Volume": 1200.0},
            {"Date": "2024-01-03", "Open": 12.0, "Close": 11.5, "High": 13.5, "Low": 11.0, "Volume": 900.0},
        ]
    )


class TestRenderKline(unittest.TestCase):
    def test_generate_kline_chart_writes_html(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_file = os.path.join(temp_dir, "chart.html")
            result = render_kline.generate_kline_chart("600519", output_file=output_file, df=build_df())

            self.assertEqual(result, output_file)
            self.assertTrue(os.path.exists(output_file))
            with open(output_file, "r", encoding="utf-8") as f:
                html = f.read()
            self.assertIn("600519 DAY 线技术分析图", html)
            self.assertIn("const rawData =", html)

    @patch("render_kline.fetch_kline_dataframe")
    def test_generate_kline_chart_uses_core_kline_service(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = build_df()

        with tempfile.TemporaryDirectory() as temp_dir:
            output_file = os.path.join(temp_dir, "chart")
            result = render_kline.generate_kline_chart("AAPL", market="AUTO", output_file=output_file)

        self.assertTrue(result.endswith(".html"))
        mock_fetch_kline_dataframe.assert_called_once_with("AAPL", "AUTO", "day", 100)


if __name__ == "__main__":
    unittest.main()
