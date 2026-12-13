#!/usr/bin/env python3

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from strategy_engine import (
    analyze_dataframe,
    analyze_portfolio,
    detect_520_strategy,
    detect_bullish_engulfing_reversal,
    detect_double_bottom,
    detect_double_top,
    detect_hammer_reversal,
    detect_low_volume_pullback,
    detect_low_volume_new_high,
    detect_macd_bearish_divergence,
    detect_macd_bullish_divergence,
    detect_oversold_rebound,
    detect_ma20_below_reversal,
    detect_low_volume_behavior,
    detect_platform_breakout,
    detect_support_breakdown,
    detect_bottom_rebound_with_volume,
    detect_unusual_turnover,
    detect_volume_breakout,
    detect_volume_price_divergence,
    detect_secondary_volume_breakout,
    detect_volume_stagnation,
    parse_args,
)


def build_dataframe(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def test_detect_520_strategy_matches_bullish_pullback():
    df = build_dataframe(
        [
            {"Date": "2026-01-01", "Close": 10.0, "MA5": 9.8, "MA20": 9.2, "ATR": 0.30},
            {"Date": "2026-01-02", "Close": 10.2, "MA5": 10.0, "MA20": 9.3, "ATR": 0.30},
            {"Date": "2026-01-03", "Close": 10.5, "MA5": 10.2, "MA20": 9.5, "ATR": 0.31},
            {"Date": "2026-01-04", "Close": 10.7, "MA5": 10.4, "MA20": 9.7, "ATR": 0.31},
            {"Date": "2026-01-05", "Close": 10.6, "MA5": 10.5, "MA20": 9.9, "ATR": 0.30},
            {"Date": "2026-01-06", "Close": 10.55, "MA5": 10.52, "MA20": 10.0, "ATR": 0.29},
        ]
    )

    result = detect_520_strategy(df)

    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_double_bottom_matches_breakout():
    df = build_dataframe(
        [
            {"Date": "2026-02-01", "Low": 10.4, "High": 10.9, "Close": 10.7, "Volume": 120},
            {"Date": "2026-02-02", "Low": 10.1, "High": 10.7, "Close": 10.4, "Volume": 130},
            {"Date": "2026-02-03", "Low": 9.8, "High": 10.4, "Close": 10.0, "Volume": 180},
            {"Date": "2026-02-04", "Low": 10.0, "High": 10.8, "Close": 10.6, "Volume": 140},
            {"Date": "2026-02-05", "Low": 10.3, "High": 11.0, "Close": 10.9, "Volume": 150},
            {"Date": "2026-02-06", "Low": 10.1, "High": 10.7, "Close": 10.4, "Volume": 120},
            {"Date": "2026-02-07", "Low": 9.85, "High": 10.5, "Close": 10.1, "Volume": 110},
            {"Date": "2026-02-08", "Low": 10.2, "High": 11.2, "Close": 11.1, "Volume": 240},
        ]
    )

    result = detect_double_bottom(df)

    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_double_top_matches_breakdown():
    df = build_dataframe(
        [
            {"Date": "2026-03-01", "Low": 12.2, "High": 12.8, "Close": 12.6, "Volume": 110},
            {"Date": "2026-03-02", "Low": 12.6, "High": 13.4, "Close": 13.2, "Volume": 140},
            {"Date": "2026-03-03", "Low": 13.0, "High": 13.9, "Close": 13.7, "Volume": 200},
            {"Date": "2026-03-04", "Low": 12.9, "High": 13.3, "Close": 13.0, "Volume": 150},
            {"Date": "2026-03-05", "Low": 13.1, "High": 13.8, "Close": 13.5, "Volume": 120},
            {"Date": "2026-03-06", "Low": 13.2, "High": 13.85, "Close": 13.3, "Volume": 115},
            {"Date": "2026-03-07", "Low": 12.5, "High": 13.1, "Close": 12.7, "Volume": 230},
        ]
    )

    result = detect_double_top(df)

    assert result["matched"] is True
    assert result["bias"] == "sell"


def test_detect_macd_bullish_divergence_matches():
    df = build_dataframe(
        [
            {"Date": "2026-04-01", "Close": 12.0, "Low": 11.9, "DIF": -0.30},
            {"Date": "2026-04-02", "Close": 11.2, "Low": 11.0, "DIF": -0.90},
            {"Date": "2026-04-03", "Close": 11.6, "Low": 11.4, "DIF": -0.60},
            {"Date": "2026-04-04", "Close": 10.8, "Low": 10.6, "DIF": -0.50},
            {"Date": "2026-04-05", "Close": 11.1, "Low": 10.9, "DIF": -0.20},
        ]
    )

    result = detect_macd_bullish_divergence(df)

    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_macd_bearish_divergence_matches():
    df = build_dataframe(
        [
            {"Date": "2026-04-01", "Close": 10.0, "High": 10.2, "DIF": 0.30},
            {"Date": "2026-04-02", "Close": 11.4, "High": 11.6, "DIF": 1.10},
            {"Date": "2026-04-03", "Close": 11.0, "High": 11.2, "DIF": 0.80},
            {"Date": "2026-04-04", "Close": 11.9, "High": 12.1, "DIF": 0.70},
            {"Date": "2026-04-05", "Close": 11.5, "High": 11.7, "DIF": 0.40},
        ]
    )

    result = detect_macd_bearish_divergence(df)

    assert result["matched"] is True
    assert result["bias"] == "sell"


def test_detect_volume_breakout_matches():
    df = build_dataframe(
        [
            {"Date": "2026-05-01", "High": 10.2, "Close": 10.0, "Volume": 100},
            {"Date": "2026-05-02", "High": 10.3, "Close": 10.1, "Volume": 95},
            {"Date": "2026-05-03", "High": 10.4, "Close": 10.2, "Volume": 102},
            {"Date": "2026-05-04", "High": 10.45, "Close": 10.25, "Volume": 98},
            {"Date": "2026-05-05", "High": 10.5, "Close": 10.3, "Volume": 99},
            {"Date": "2026-05-06", "High": 10.9, "Close": 10.85, "Volume": 180},
        ]
    )

    result = detect_volume_breakout(df)

    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_volume_stagnation_matches():
    df = build_dataframe(
        [
            {"Date": "2026-06-01", "Open": 10.1, "High": 10.3, "Close": 10.2, "Volume": 100},
            {"Date": "2026-06-02", "Open": 10.2, "High": 10.5, "Close": 10.4, "Volume": 105},
            {"Date": "2026-06-03", "Open": 10.4, "High": 10.8, "Close": 10.7, "Volume": 110},
            {"Date": "2026-06-04", "Open": 10.72, "High": 11.1, "Close": 10.74, "Volume": 210},
        ]
    )

    result = detect_volume_stagnation(df)

    assert result["matched"] is True
    assert result["bias"] == "sell"


def test_detect_low_volume_pullback_matches():
    df = build_dataframe(
        [
            {"Date": "2026-07-01", "Close": 10.0, "Low": 9.9, "Volume": 160, "MA20": 9.6},
            {"Date": "2026-07-02", "Close": 10.4, "Low": 10.2, "Volume": 170, "MA20": 9.7},
            {"Date": "2026-07-03", "Close": 10.9, "Low": 10.8, "Volume": 180, "MA20": 9.9},
            {"Date": "2026-07-04", "Close": 11.2, "Low": 11.0, "Volume": 175, "MA20": 10.1},
            {"Date": "2026-07-05", "Close": 10.95, "Low": 10.75, "Volume": 80, "MA20": 10.3},
        ]
    )

    result = detect_low_volume_pullback(df)

    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_platform_breakout_matches():
    df = build_dataframe(
        [
            {"Date": "2026-08-01", "Open": 10.0, "High": 10.2, "Low": 9.9, "Close": 10.05, "Volume": 100},
            {"Date": "2026-08-02", "Open": 10.05, "High": 10.22, "Low": 9.98, "Close": 10.10, "Volume": 102},
            {"Date": "2026-08-03", "Open": 10.08, "High": 10.18, "Low": 10.0, "Close": 10.12, "Volume": 96},
            {"Date": "2026-08-04", "Open": 10.1, "High": 10.21, "Low": 10.02, "Close": 10.11, "Volume": 101},
            {"Date": "2026-08-05", "Open": 10.12, "High": 10.24, "Low": 10.05, "Close": 10.13, "Volume": 98},
            {"Date": "2026-08-06", "Open": 10.15, "High": 10.55, "Low": 10.12, "Close": 10.50, "Volume": 140},
        ]
    )

    result = detect_platform_breakout(df)

    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_low_volume_new_high_matches():
    df = build_dataframe(
        [
            {"Date": "2026-09-01", "Close": 10.0, "High": 10.1, "Volume": 150, "MA5": 9.9, "MA20": 9.5},
            {"Date": "2026-09-02", "Close": 10.4, "High": 10.45, "Volume": 170, "MA5": 10.1, "MA20": 9.6},
            {"Date": "2026-09-03", "Close": 10.8, "High": 10.85, "Volume": 180, "MA5": 10.3, "MA20": 9.8},
            {"Date": "2026-09-04", "Close": 11.1, "High": 11.15, "Volume": 175, "MA5": 10.6, "MA20": 10.0},
            {"Date": "2026-09-05", "Close": 11.35, "High": 11.40, "Volume": 120, "MA5": 10.95, "MA20": 10.2},
        ]
    )

    result = detect_low_volume_new_high(df)

    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_hammer_reversal_matches():
    df = build_dataframe(
        [
            {"Date": "2026-10-01", "Open": 10.8, "High": 10.9, "Low": 10.4, "Close": 10.5, "Volume": 130},
            {"Date": "2026-10-02", "Open": 10.5, "High": 10.55, "Low": 10.0, "Close": 10.1, "Volume": 140},
            {"Date": "2026-10-03", "Open": 10.05, "High": 10.12, "Low": 9.45, "Close": 10.02, "Volume": 180},
        ]
    )

    result = detect_hammer_reversal(df)

    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_support_breakdown_matches():
    df = build_dataframe(
        [
            {"Date": "2026-11-01", "Low": 10.4, "Close": 10.6, "Volume": 110, "MA20": 10.5},
            {"Date": "2026-11-02", "Low": 10.5, "Close": 10.8, "Volume": 105, "MA20": 10.55},
            {"Date": "2026-11-03", "Low": 10.45, "Close": 10.7, "Volume": 108, "MA20": 10.58},
            {"Date": "2026-11-04", "Low": 10.42, "Close": 10.5, "Volume": 112, "MA20": 10.57},
            {"Date": "2026-11-05", "Low": 9.9, "Close": 10.0, "Volume": 170, "MA20": 10.56},
        ]
    )

    result = detect_support_breakdown(df)

    assert result["matched"] is True
    assert result["bias"] == "sell"


def test_detect_bullish_engulfing_reversal_matches():
    df = build_dataframe(
        [
            {"Date": "2026-12-01", "Open": 10.9, "High": 11.0, "Low": 10.5, "Close": 10.6, "Volume": 120},
            {"Date": "2026-12-02", "Open": 10.55, "High": 10.95, "Low": 10.45, "Close": 10.92, "Volume": 160},
        ]
    )

    result = detect_bullish_engulfing_reversal(df)

    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_analyze_dataframe_returns_structured_summary():
    df = build_dataframe(
        [
            {"Date": "2026-08-01", "Close": 10.0, "MA5": 9.9, "MA20": 9.4, "ATR": 0.25, "High": 10.1, "Low": 9.8, "Volume": 120},
            {"Date": "2026-08-02", "Close": 10.3, "MA5": 10.0, "MA20": 9.5, "ATR": 0.25, "High": 10.4, "Low": 10.0, "Volume": 118},
            {"Date": "2026-08-03", "Close": 10.5, "MA5": 10.2, "MA20": 9.7, "ATR": 0.24, "High": 10.6, "Low": 10.3, "Volume": 122},
            {"Date": "2026-08-04", "Close": 10.7, "MA5": 10.4, "MA20": 9.9, "ATR": 0.24, "High": 10.8, "Low": 10.5, "Volume": 124},
            {"Date": "2026-08-05", "Close": 10.62, "MA5": 10.56, "MA20": 10.0, "ATR": 0.23, "High": 10.7, "Low": 10.55, "Volume": 90},
        ]
    )

    report = analyze_dataframe(df, symbol="600519", market="CN")

    assert report["meta"]["symbol"] == "600519"
    assert report["summary"]["decision"] in {"buy", "hold", "sell", "watch"}
    assert "matches" in report
    assert isinstance(report["matches"], list)
    assert "platform-breakout" in report["meta"]["templates"]


def test_parse_args_accepts_portfolio_mode():
    args = parse_args(["--portfolio", "~/.local/share/agent-skills/invest/portfolio.json", "--market", "CN"])

    assert args.portfolio == "~/.local/share/agent-skills/invest/portfolio.json"
    assert args.market == "CN"
    assert args.symbol is None


@patch("strategy_engine.fetch_strategy_report")
def test_analyze_portfolio_filters_market_and_returns_strategy_table(mock_fetch_strategy_report, tmp_path):
    def fake_fetch(symbol: str, market: str = "AUTO", period: str = "day", limit: int = 120):
        if symbol == "603690":
            return {
                "meta": {"symbol": symbol, "market": market, "records": 120, "templates": ["low-volume-pullback"]},
                "summary": {"decision": "buy", "matched_count": 1, "bias_count": {"buy": 1, "sell": 0}},
                "matches": [{"template": "low-volume-pullback", "matched": True, "bias": "buy", "reason": "ok", "evidence": {}}],
            }
        return {
            "meta": {"symbol": symbol, "market": market, "records": 120, "templates": ["strategy-520-pullback"]},
            "summary": {"decision": "hold", "matched_count": 0, "bias_count": {"buy": 0, "sell": 0}},
            "matches": [],
        }

    mock_fetch_strategy_report.side_effect = fake_fetch

    portfolio_path = tmp_path / "portfolio.json"
    portfolio_path.write_text(
        json.dumps(
            {
                "holdings": [
                    {"证券代码": "603690", "证券名称": "至纯科技", "market": "CN", "持仓数量": 100, "成本价": 25.0},
                    {"证券代码": "600519", "证券名称": "贵州茅台", "market": "CN", "持仓数量": 10, "成本价": 1500.0},
                    {"证券代码": "AAPL", "证券名称": "Apple", "market": "US", "持仓数量": 5, "成本价": 200.0},
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    report = analyze_portfolio(str(portfolio_path), market="CN", period="day", limit=120)

    assert report["meta"]["market_filter"] == "CN"
    assert report["summary"]["total"] == 2
    assert report["summary"]["analyzed"] == 2
    assert report["summary"]["decision_count"]["buy"] >= 1
    assert all(item["market"] == "CN" for item in report["results"])


def test_detect_oversold_rebound_matches():
    df = build_dataframe(
        [
            {"Date": "2026-05-01", "Open": 10.0, "High": 10.0, "Low": 10.0, "Close": 10.0, "MA20": 11.5, "RSI6": 15.0, "J": -5.0, "ATR": 0.3, "Volume": 100},
            {"Date": "2026-05-02", "Open": 9.7, "High": 10.1, "Low": 9.6, "Close": 10.05, "MA20": 11.4, "RSI6": 18.0, "J": -2.0, "ATR": 0.3, "Volume": 110},
        ]
    )
    result = detect_oversold_rebound(df)
    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_bottom_rebound_with_volume_matches():
    df = build_dataframe(
        [
            {"Date": "2026-05-01", "Open": 10.5, "High": 11.2, "Low": 10.4, "Close": 10.8, "Volume": 100, "ATR": 0.3},
            {"Date": "2026-05-02", "Open": 10.8, "High": 11.0, "Low": 10.3, "Close": 10.5, "Volume": 100, "ATR": 0.3},
            {"Date": "2026-05-03", "Open": 10.5, "High": 10.7, "Low": 10.1, "Close": 10.2, "Volume": 100, "ATR": 0.3},
            {"Date": "2026-05-04", "Open": 10.2, "High": 10.4, "Low": 9.8, "Close": 9.9, "Volume": 100, "ATR": 0.3},
            {"Date": "2026-05-05", "Open": 9.8, "High": 10.2, "Low": 9.8, "Close": 10.10, "Volume": 200, "ATR": 0.3},
        ]
    )
    result = detect_bottom_rebound_with_volume(df)
    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_ma20_below_reversal_macd_shortening_matches():
    df = build_dataframe(
        [
            {"Date": "1", "Open": 10.0, "High": 10.0, "Low": 9.5, "Close": 9.7, "MA5": 10.2, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 20.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "2", "Open": 9.7, "High": 9.9, "Low": 9.4, "Close": 9.8, "MA5": 10.1, "MA20": 11.0, "DIF": -0.45, "DEA": -0.30, "K": 21.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "3", "Open": 9.8, "High": 10.1, "Low": 9.5, "Close": 9.95, "MA5": 9.9, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 22.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "4", "Open": 9.95, "High": 10.2, "Low": 9.6, "Close": 10.12, "MA5": 9.8, "MA20": 11.0, "DIF": -0.45, "DEA": -0.30, "K": 23.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "5", "Open": 10.12, "High": 10.4, "Low": 9.7, "Close": 10.30, "MA5": 10.0, "MA20": 11.0, "DIF": -0.40, "DEA": -0.30, "K": 24.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
        ]
    )
    result = detect_ma20_below_reversal(df)
    assert result["matched"] is True
    assert result["bias"] == "buy"
    assert "股价在 MA20 均线下方受到大趋势压制" in result["reason"]
    assert "macd_hist" in result["evidence"]


def test_detect_ma20_below_reversal_kdj_cross_matches():
    df = build_dataframe(
        [
            {"Date": "1", "Open": 10.0, "High": 10.0, "Low": 9.5, "Close": 9.7, "MA5": 10.2, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 20.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "2", "Open": 9.7, "High": 9.9, "Low": 9.4, "Close": 9.8, "MA5": 10.1, "MA20": 11.0, "DIF": -0.45, "DEA": -0.30, "K": 21.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "3", "Open": 9.8, "High": 10.1, "Low": 9.5, "Close": 9.95, "MA5": 9.9, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 22.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "4", "Open": 9.95, "High": 10.2, "Low": 9.6, "Close": 10.12, "MA5": 9.8, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 20.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "5", "Open": 10.12, "High": 10.4, "Low": 9.7, "Close": 10.30, "MA5": 10.0, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 28.0, "D": 24.0, "ATR": 0.3, "Volume": 100},
        ]
    )
    result = detect_ma20_below_reversal(df)
    assert result["matched"] is True
    assert result["bias"] == "buy"


def test_detect_ma20_below_reversal_no_match():
    # Close > MA20 (fails压制背景)
    df = build_dataframe(
        [
            {"Date": "1", "Open": 10.0, "High": 10.0, "Low": 9.5, "Close": 9.7, "MA5": 10.2, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 20.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "2", "Open": 9.7, "High": 9.9, "Low": 9.4, "Close": 9.8, "MA5": 10.1, "MA20": 11.0, "DIF": -0.45, "DEA": -0.30, "K": 21.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "3", "Open": 9.8, "High": 10.1, "Low": 9.5, "Close": 9.95, "MA5": 9.9, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 22.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "4", "Open": 9.95, "High": 10.2, "Low": 9.6, "Close": 10.12, "MA5": 9.8, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 20.0, "D": 25.0, "ATR": 0.3, "Volume": 100},
            {"Date": "5", "Open": 10.12, "High": 11.4, "Low": 9.7, "Close": 11.30, "MA5": 10.0, "MA20": 11.0, "DIF": -0.50, "DEA": -0.30, "K": 28.0, "D": 24.0, "ATR": 0.3, "Volume": 100},
        ]
    )
    result = detect_ma20_below_reversal(df)
    assert result["matched"] is False


def test_detect_unusual_turnover_high_volume_up_matches():
    df = build_dataframe(
        [
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 11.0, "Low": 9.9, "Close": 10.8, "Volume": 300.0, "ATR": 0.3},
        ]
    )
    result = detect_unusual_turnover(df)
    assert result["matched"] is True
    assert result["bias"] == "buy"
    assert result["evidence"]["type"] == "high_volume_up"


def test_detect_unusual_turnover_high_volume_down_matches():
    df = build_dataframe(
        [
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.1, "Low": 9.0, "Close": 9.2, "Volume": 300.0, "ATR": 0.3},
        ]
    )
    result = detect_unusual_turnover(df)
    assert result["matched"] is True
    assert result["bias"] == "sell"
    assert result["evidence"]["type"] == "high_volume_down"


def test_detect_unusual_turnover_low_volume_extreme_matches():
    df = build_dataframe(
        [
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.1, "Low": 9.9, "Close": 10.0, "Volume": 15.0, "ATR": 0.3},
        ]
    )
    result = detect_unusual_turnover(df)
    assert result["matched"] is True
    assert result["bias"] == "buy"
    assert result["evidence"]["type"] == "low_volume_extreme"


def test_detect_volume_price_divergence_bearish_matches():
    df = build_dataframe(
        [
            {"High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.3, "Low": 9.9, "Close": 10.1, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.4, "Low": 9.9, "Close": 10.2, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.5, "Low": 10.0, "Close": 10.3, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.6, "Low": 10.1, "Close": 10.4, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.7, "Low": 10.2, "Close": 10.5, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.6, "Low": 10.1, "Close": 10.3, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.5, "Low": 10.0, "Close": 10.2, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.4, "Low": 9.9, "Close": 10.1, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.5, "Low": 10.0, "Close": 10.2, "Volume": 100.0, "ATR": 0.3},
            {"High": 11.2, "Low": 10.7, "Close": 11.0, "Volume": 60.0, "ATR": 0.3},
        ]
    )
    result = detect_volume_price_divergence(df)
    assert result["matched"] is True
    assert result["bias"] == "sell"
    assert result["evidence"]["type"] == "bearish_divergence"


def test_detect_volume_price_divergence_bullish_matches():
    df = build_dataframe(
        [
            {"High": 10.2, "Low": 9.8, "Close": 10.0, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.1, "Low": 9.7, "Close": 9.9, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.0, "Low": 9.6, "Close": 9.8, "Volume": 100.0, "ATR": 0.3},
            {"High": 9.9, "Low": 9.5, "Close": 9.7, "Volume": 100.0, "ATR": 0.3},
            {"High": 9.8, "Low": 9.4, "Close": 9.6, "Volume": 100.0, "ATR": 0.3},
            {"High": 9.7, "Low": 9.3, "Close": 9.5, "Volume": 100.0, "ATR": 0.3},
            {"High": 9.8, "Low": 9.4, "Close": 9.6, "Volume": 100.0, "ATR": 0.3},
            {"High": 9.9, "Low": 9.5, "Close": 9.7, "Volume": 100.0, "ATR": 0.3},
            {"High": 10.0, "Low": 9.6, "Close": 9.8, "Volume": 100.0, "ATR": 0.3},
            {"High": 9.9, "Low": 9.5, "Close": 9.7, "Volume": 100.0, "ATR": 0.3},
            {"High": 9.2, "Low": 8.8, "Close": 9.0, "Volume": 50.0, "ATR": 0.3},
        ]
    )
    result = detect_volume_price_divergence(df)
    assert result["matched"] is True
    assert result["bias"] == "buy"
    assert result["evidence"]["type"] == "bullish_divergence"


def test_detect_low_volume_behavior_advance():
    df = build_dataframe(
        [
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.5, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.5, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.5, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.5, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 11.0, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 11.0, "High": 11.5, "Low": 10.9, "Close": 11.1, "Volume": 50.0, "MA5": 10.6, "MA20": 10.0, "ATR": 0.3},
        ]
    )
    result = detect_low_volume_behavior(df)
    assert result["matched"] is True
    assert result["bias"] == "sell"
    assert result["evidence"]["type"] == "low_volume_advance"


def test_detect_low_volume_behavior_decline():
    df = build_dataframe(
        [
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.5, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.5, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.5, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 10.5, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 10.0, "High": 10.2, "Low": 9.8, "Close": 11.0, "Volume": 100.0, "MA5": 10.5, "MA20": 10.0, "ATR": 0.3},
            {"Open": 11.0, "High": 11.1, "Low": 10.7, "Close": 10.9, "Volume": 50.0, "MA5": 10.6, "MA20": 10.0, "ATR": 0.3},
        ]
    )
    result = detect_low_volume_behavior(df)
    assert result["matched"] is True
    assert result["bias"] == "buy"
    assert result["evidence"]["type"] == "low_volume_decline"


def test_detect_secondary_volume_breakout_matches():
    rows = []
    # 0 to 4: baseline days
    for day in range(5):
        rows.append({"Date": f"{day+1}", "Open": 10.0, "High": 10.1, "Low": 9.9, "Close": 10.0, "Volume": 100.0, "ATR": 0.3})
    
    # 5: spike day
    rows.append({"Date": "6", "Open": 10.0, "High": 10.6, "Low": 9.9, "Close": 10.5, "Volume": 250.0, "ATR": 0.3})
    
    # 6 to 18: pullback days (13 days, Volume = 80, Close = 10.35, High = 10.4)
    for day in range(6, 19):
        rows.append({"Date": f"{day+1}", "Open": 10.4, "High": 10.4, "Low": 10.3, "Close": 10.35, "Volume": 80.0, "ATR": 0.3})
        
    # 19: breakout day
    rows.append({"Date": "20", "Open": 10.5, "High": 11.0, "Low": 10.4, "Close": 10.9, "Volume": 180.0, "ATR": 0.3})
    
    df = build_dataframe(rows)
    result = detect_secondary_volume_breakout(df)
    assert result["matched"] is True
    assert result["bias"] == "buy"
    assert result["evidence"]["spike_date"] == "6"





