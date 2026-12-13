import os
import sys
from unittest.mock import patch

import pandas as pd
import pytest

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

import fetch_all


def build_df():
    return pd.DataFrame(
        [
            {
                "Date": "2024-01-01",
                "Close": 11.0,
                "Volume": 1000.0,
                "DIF": 0.1,
                "DEA": 0.05,
                "MACD": 0.1,
                "RSI6": 45.0,
                "MA5": 10.8,
                "MA20": 10.5,
                "K": 60.0,
                "D": 55.0,
                "J": 70.0,
                "UP": 12.5,
                "DN": 9.5,
                "OBV(万)": 0.1,
                "ATR": 0.8,
                "SAR": 10.2,
                "Trend": "向上(持股)",
            },
            {
                "Date": "2024-01-02",
                "Close": 12.0,
                "Volume": 1200.0,
                "DIF": 0.2,
                "DEA": 0.1,
                "MACD": 0.2,
                "RSI6": 55.0,
                "MA5": 11.2,
                "MA20": 10.7,
                "K": 68.0,
                "D": 60.0,
                "J": 84.0,
                "UP": 13.0,
                "DN": 10.0,
                "OBV(万)": 0.22,
                "ATR": 0.9,
                "SAR": 10.8,
                "Trend": "向上(持股)",
            },
        ]
    )


class TestFetchAll:
    @patch("fetch_all.fetch_indicator_dataframe")
    def test_get_comprehensive_report_returns_table_and_json_channels(self, mock_fetch_indicator_dataframe):
        mock_fetch_indicator_dataframe.return_value = build_df()

        result = fetch_all.get_comprehensive_report("600519", market="AUTO", period="day", limit=2)

        assert result["table"]["Date"].tolist() == ["2024-01-01", "2024-01-02"]
        assert result["table"]["Vol(万)"].tolist() == [0.1, 0.12]
        assert result["json"]["meta"]["symbol"] == "600519"
        assert result["json"]["meta"]["period"] == "day"
        assert result["json"]["summary"]["score"] == 3
        assert result["json"]["summary"]["advice"] == "🌟 强烈看多"
        assert result["json"]["records"][-1]["Date"] == "2024-01-02"
        assert result["json"]["summary"]["suggested_stop_loss"] == pytest.approx(10.2)
        kwargs = mock_fetch_indicator_dataframe.call_args.kwargs
        assert kwargs["indicators"] == ["ma", "macd", "rsi", "kdj", "boll", "obv", "atr", "sar"]
        assert kwargs["indicator_params"]["ma"]["periods"] == (5, 10, 20, 60)

    @patch("fetch_all.fetch_indicator_dataframe", return_value=None)
    def test_get_comprehensive_report_returns_none_when_pipeline_fails(self, mock_fetch_indicator_dataframe):
        result = fetch_all.get_comprehensive_report("600519", market="CN", period="day", limit=2)
        assert result is None

    @patch("fetch_all.fetch_indicator_dataframe")
    def test_main_prints_table_and_json_channels(self, mock_fetch_indicator_dataframe, capsys):
        mock_fetch_indicator_dataframe.return_value = build_df()

        exit_code = fetch_all.main(["600519", "--market", "CN", "--period", "day", "--limit", "2"])

        captured = capsys.readouterr()
        assert exit_code == 0
        assert "Date" in captured.out
        assert '"symbol": "600519"' in captured.out
        assert '"summary"' in captured.out

    @patch("fetch_all.fetch_indicator_dataframe")
    def test_main_supports_json_only_output(self, mock_fetch_indicator_dataframe, capsys):
        mock_fetch_indicator_dataframe.return_value = build_df()

        exit_code = fetch_all.main(
            ["600519", "--market", "CN", "--period", "day", "--limit", "2", "--json-only"]
        )

        captured = capsys.readouterr()
        assert exit_code == 0
        assert '"symbol": "600519"' in captured.out
        assert "## JSON" in captured.out
        assert "Date  Close" not in captured.out
        assert "🧠 Redhood 综合诊断结果" not in captured.out

    @patch("fetch_all.fetch_indicator_dataframe")
    def test_main_supports_table_only_output(self, mock_fetch_indicator_dataframe, capsys):
        mock_fetch_indicator_dataframe.return_value = build_df()

        exit_code = fetch_all.main(
            ["600519", "--market", "CN", "--period", "day", "--limit", "2", "--table-only"]
        )

        captured = capsys.readouterr()
        assert exit_code == 0
        assert "Date" in captured.out
        assert "🧠 Redhood 综合诊断结果" in captured.out
        assert "## JSON" not in captured.out
        assert '"symbol": "600519"' not in captured.out

    def test_main_rejects_json_only_and_table_only_together(self):
        with pytest.raises(SystemExit):
            fetch_all.main(["600519", "--json-only", "--table-only"])
