import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.indicator_pipeline import (
    build_indicator_dataframe,
    calculate_required_fetch_limit,
    fetch_indicator_dataframe,
)


def build_df():
    return pd.DataFrame(
        [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0},
            {"Date": "2024-01-02", "Open": 11.0, "Close": 12.0, "High": 13.0, "Low": 10.0, "Volume": 1200.0},
            {"Date": "2024-01-03", "Open": 12.0, "Close": 11.5, "High": 13.5, "Low": 11.0, "Volume": 900.0},
            {"Date": "2024-01-04", "Open": 11.5, "Close": 13.0, "High": 14.0, "Low": 11.2, "Volume": 1300.0},
            {"Date": "2024-01-05", "Open": 13.0, "Close": 14.0, "High": 14.5, "Low": 12.8, "Volume": 1400.0},
        ]
    )


class TestIndicatorPipeline:
    def test_build_indicator_dataframe_supports_multiple_indicators(self):
        result = build_indicator_dataframe(
            build_df(),
            indicators=["ma", "macd", "obv"],
            indicator_params={"ma": {"periods": (2, 3), "calc_type": "BOTH"}},
        )

        assert {"MA2", "EMA3", "DIF", "DEA", "MACD", "OBV(万)", "OBVM(万)"}.issubset(result.columns)

    def test_calculate_required_fetch_limit_uses_indicator_warmups(self):
        fetch_limit = calculate_required_fetch_limit(
            30,
            indicators=["ma", "obv", "sar"],
            indicator_params={"ma": {"periods": (5, 10, 250)}, "obv": {"m": 20}},
        )

        assert fetch_limit == 750

    @patch("invest_core.kline_service.fetch_kline_dataframe")
    def test_fetch_indicator_dataframe_fetches_and_filters_data(self, mock_fetch_kline):
        mock_fetch_kline.return_value = build_df()

        result = fetch_indicator_dataframe(
            "600519",
            market="AUTO",
            limit=2,
            start_date="2024-01-02",
            end_date="2024-01-05",
            indicators=["ma", "rsi"],
            indicator_params={"ma": {"periods": (2,), "calc_type": "MA"}},
        )

        assert result["Date"].tolist() == ["2024-01-04", "2024-01-05"]
        assert {"MA2", "RSI6", "RSI12", "RSI24"}.issubset(result.columns)
        mock_fetch_kline.assert_called_once()
