import os
import sys
from unittest.mock import patch

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

import merge_indicators


def build_df():
    return pd.DataFrame(
        [
            {"Date": "2024-01-02", "Open": 11.0, "High": 13.0, "Low": 10.0, "Close": 12.0, "Volume": 1200.0, "MA5": 11.5},
            {"Date": "2024-01-01", "Open": 10.0, "High": 12.0, "Low": 9.0, "Close": 11.0, "Volume": 1000.0, "MA5": 11.0},
        ]
    )


class TestMergeIndicators:
    @patch("merge_indicators.fetch_indicator_dataframe")
    def test_fetch_and_merge_all_returns_table_and_json_channels(self, mock_fetch_indicator_dataframe):
        mock_fetch_indicator_dataframe.return_value = build_df()

        result = merge_indicators.fetch_and_merge_all("600519", market="AUTO", period="day", limit=100)

        assert result["table"]["Date"].tolist() == ["2024-01-01", "2024-01-02"]
        assert result["json"]["meta"]["symbol"] == "600519"
        assert result["json"]["meta"]["period"] == "day"
        assert result["json"]["summary"]["row_count"] == 2
        assert result["json"]["summary"]["column_count"] == 7
        assert result["json"]["records"][0]["Date"] == "2024-01-01"
        assert result["json"]["summary"]["indicator_columns"] == ["MA5"]
        kwargs = mock_fetch_indicator_dataframe.call_args.kwargs
        assert kwargs["indicators"] == merge_indicators.DEFAULT_INDICATORS
        assert kwargs["indicator_params"]["ma"]["periods"] == (5, 10, 20, 60, 120, 250)

    @patch("merge_indicators.fetch_and_merge_all", return_value=None)
    def test_main_exits_non_zero_when_generation_fails(self, mock_fetch_and_merge_all):
        exit_code = merge_indicators.main(["600519"])

        assert exit_code == 1
        mock_fetch_and_merge_all.assert_called_once_with("600519", "AUTO", "day", 100)

    def test_main_rejects_invalid_period(self):
        with patch.object(sys, "argv", ["merge_indicators.py", "600519", "--period", "hour"]):
            try:
                merge_indicators.main()
            except SystemExit as exc:
                assert exc.code == 2
            else:
                raise AssertionError("expected SystemExit")

    @patch("merge_indicators.fetch_indicator_dataframe")
    def test_main_prints_table_and_json_channels(self, mock_fetch_indicator_dataframe, capsys):
        mock_fetch_indicator_dataframe.return_value = build_df()

        exit_code = merge_indicators.main(["600519", "--market", "CN", "--period", "day", "--limit", "100"])

        captured = capsys.readouterr()
        assert exit_code == 0
        assert "全量指标合并完成 快照" in captured.out
        assert '"symbol": "600519"' in captured.out
        assert '"records"' in captured.out
        assert "MA5" in captured.out

    @patch("merge_indicators.fetch_indicator_dataframe")
    def test_main_supports_json_only_output(self, mock_fetch_indicator_dataframe, capsys):
        mock_fetch_indicator_dataframe.return_value = build_df()

        exit_code = merge_indicators.main(
            ["600519", "--market", "CN", "--period", "day", "--limit", "100", "--json-only"]
        )

        captured = capsys.readouterr()
        assert exit_code == 0
        assert "## JSON" in captured.out
        assert '"symbol": "600519"' in captured.out
        assert "全量指标合并完成 快照" not in captured.out
        assert "📊 字段总数" not in captured.out

    @patch("merge_indicators.fetch_indicator_dataframe")
    def test_main_supports_table_only_output(self, mock_fetch_indicator_dataframe, capsys):
        mock_fetch_indicator_dataframe.return_value = build_df()

        exit_code = merge_indicators.main(
            ["600519", "--market", "CN", "--period", "day", "--limit", "100", "--table-only"]
        )

        captured = capsys.readouterr()
        assert exit_code == 0
        assert "全量指标合并完成 快照" in captured.out
        assert "📊 字段总数" in captured.out
        assert "## JSON" not in captured.out
        assert '"symbol": "600519"' not in captured.out

    def test_main_rejects_json_only_and_table_only_together(self):
        try:
            merge_indicators.main(["600519", "--json-only", "--table-only"])
        except SystemExit as exc:
            assert exc.code == 2
        else:
            raise AssertionError("expected SystemExit")
