import os
import sys

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.indicators import (
    calculate_atr,
    calculate_boll,
    calculate_kdj,
    calculate_ma_ema,
    calculate_macd,
    calculate_obv,
    calculate_rsi,
    calculate_sar,
)


def build_df():
    return pd.DataFrame(
        [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0},
            {"Date": "2024-01-02", "Open": 11.0, "Close": 12.0, "High": 13.0, "Low": 10.0, "Volume": 1200.0},
            {"Date": "2024-01-03", "Open": 12.0, "Close": 11.5, "High": 13.5, "Low": 11.0, "Volume": 900.0},
            {"Date": "2024-01-04", "Open": 11.5, "Close": 13.0, "High": 14.0, "Low": 11.2, "Volume": 1300.0},
            {"Date": "2024-01-05", "Open": 13.0, "Close": 14.0, "High": 14.5, "Low": 12.8, "Volume": 1400.0},
            {"Date": "2024-01-06", "Open": 14.0, "Close": 13.8, "High": 14.2, "Low": 13.1, "Volume": 1100.0},
        ]
    )


class TestCoreIndicators:
    def test_calculate_ma_ema(self):
        result = calculate_ma_ema(build_df(), periods=(2, 3), calc_type="BOTH")
        assert {"MA2", "MA3", "EMA2", "EMA3"}.issubset(result.columns)
        assert result.iloc[-1]["MA2"] == 13.9

    def test_calculate_macd(self):
        result = calculate_macd(build_df(), fast_period=2, slow_period=3, signal_period=2)
        assert {"DIF", "DEA", "MACD"}.issubset(result.columns)
        assert pd.notna(result.iloc[-1]["MACD"])

    def test_calculate_rsi(self):
        result = calculate_rsi(build_df(), periods=(2, 3))
        assert {"RSI2", "RSI3"}.issubset(result.columns)
        assert result["RSI2"].between(0, 100).all()

    def test_calculate_kdj(self):
        result = calculate_kdj(build_df(), n=3, m1=3, m2=3)
        assert {"K", "D", "J"}.issubset(result.columns)
        assert pd.notna(result.iloc[-1]["J"])

    def test_calculate_boll(self):
        result = calculate_boll(build_df(), n=3, k=2.0)
        assert {"MB", "UP", "DN"}.issubset(result.columns)
        assert result.iloc[-1]["UP"] >= result.iloc[-1]["MB"] >= result.iloc[-1]["DN"]

    def test_calculate_obv(self):
        result = calculate_obv(build_df(), m=3)
        assert {"OBV(万)", "OBVM(万)"}.issubset(result.columns)
        assert pd.notna(result.iloc[-1]["OBV(万)"])

    def test_calculate_atr(self):
        result = calculate_atr(build_df(), period=3)
        assert {"TR", "ATR"}.issubset(result.columns)
        assert pd.notna(result.iloc[-1]["ATR"])

    def test_calculate_sar(self):
        result = calculate_sar(build_df(), step=0.02, max_step=0.2)
        assert {"SAR", "Trend"}.issubset(result.columns)
        assert result["Trend"].isin(["向上(持股)", "向下(持币)"]).all()
