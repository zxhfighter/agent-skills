import os
import tempfile

import pandas as pd

from invest_core.kline_chart_service import generate_kline_chart_html, write_kline_chart_html


def build_df():
    return pd.DataFrame(
        [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0},
            {"Date": "2024-01-02", "Open": 11.0, "Close": 12.0, "High": 13.0, "Low": 10.0, "Volume": 1200.0},
            {"Date": "2024-01-03", "Open": 12.0, "Close": 11.5, "High": 13.5, "Low": 11.0, "Volume": 900.0},
        ]
    )


def test_generate_kline_chart_html_contains_expected_sections():
    html = generate_kline_chart_html("600519", "day", build_df())

    assert "600519 DAY 线技术分析图" in html
    assert "const rawData =" in html
    assert "echarts.min.js" in html


def test_write_kline_chart_html_writes_file():
    with tempfile.TemporaryDirectory() as temp_dir:
        output_path = write_kline_chart_html("AAPL", "week", build_df(), output_file=os.path.join(temp_dir, "chart"))

        assert output_path.endswith(".html")
        assert os.path.exists(output_path)
