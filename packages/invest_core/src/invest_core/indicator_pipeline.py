from __future__ import annotations

from typing import Any

import pandas as pd

from invest_core.data_fetcher import TencentClient
from invest_core.data_utils.symbol import infer_market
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

DEFAULT_INDICATORS = ["ma", "macd", "rsi", "kdj", "boll", "obv", "atr", "sar"]
REQUIRED_COLUMNS = ["Date", "Open", "Close", "High", "Low", "Volume"]


def _ma_warmup(params: dict[str, Any]) -> int:
    periods = params.get("periods", (5, 10, 20))
    max_period = max(periods) if periods else 20
    return max(max_period * 3, 200)


def _macd_warmup(params: dict[str, Any]) -> int:
    return max(int(params.get("slow_period", 26)) * 5, 200)


def _rsi_warmup(params: dict[str, Any]) -> int:
    periods = params.get("periods", (6, 12, 24))
    max_period = max(periods) if periods else 24
    return max(max_period * 5, 200)


def _fixed_200(_: dict[str, Any]) -> int:
    return 200


def _obv_warmup(params: dict[str, Any]) -> int:
    return max(int(params.get("m", 30)) * 5, 300)


def _atr_warmup(params: dict[str, Any]) -> int:
    return max(int(params.get("period", 14)) * 5, 200)


def _fixed_300(_: dict[str, Any]) -> int:
    return 300


INDICATOR_REGISTRY = {
    "ma": {
        "calculator": calculate_ma_ema,
        "default_params": {"periods": (5, 10, 20), "calc_type": "MA"},
        "warmup": _ma_warmup,
    },
    "macd": {
        "calculator": calculate_macd,
        "default_params": {"fast_period": 12, "slow_period": 26, "signal_period": 9},
        "warmup": _macd_warmup,
    },
    "rsi": {
        "calculator": calculate_rsi,
        "default_params": {"periods": (6, 12, 24)},
        "warmup": _rsi_warmup,
    },
    "kdj": {
        "calculator": calculate_kdj,
        "default_params": {"n": 9, "m1": 3, "m2": 3},
        "warmup": _fixed_200,
    },
    "boll": {
        "calculator": calculate_boll,
        "default_params": {"n": 20, "k": 2.0},
        "warmup": _fixed_200,
    },
    "obv": {
        "calculator": calculate_obv,
        "default_params": {"m": 30},
        "warmup": _obv_warmup,
    },
    "atr": {
        "calculator": calculate_atr,
        "default_params": {"period": 14},
        "warmup": _atr_warmup,
    },
    "sar": {
        "calculator": calculate_sar,
        "default_params": {"step": 0.02, "max_step": 0.20},
        "warmup": _fixed_300,
    },
}


def normalize_indicator_names(indicators: list[str] | tuple[str, ...] | None = None) -> list[str]:
    names = indicators or DEFAULT_INDICATORS
    normalized = [name.lower() for name in names]
    unknown = [name for name in normalized if name not in INDICATOR_REGISTRY]
    if unknown:
        raise ValueError(f"未知指标: {', '.join(unknown)}")
    return normalized


def build_indicator_params(indicators: list[str] | tuple[str, ...] | None = None, indicator_params: dict[str, dict[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    resolved = normalize_indicator_names(indicators)
    custom_params = indicator_params or {}
    params_by_indicator: dict[str, dict[str, Any]] = {}

    for name in resolved:
        params = dict(INDICATOR_REGISTRY[name]["default_params"])
        params.update(custom_params.get(name, {}))
        params_by_indicator[name] = params

    return params_by_indicator


def calculate_required_fetch_limit(limit: int, indicators: list[str] | tuple[str, ...] | None = None, indicator_params: dict[str, dict[str, Any]] | None = None) -> int:
    params_by_indicator = build_indicator_params(indicators, indicator_params)
    warmups = [INDICATOR_REGISTRY[name]["warmup"](params) for name, params in params_by_indicator.items()]
    return max([limit, 200, *warmups])


def build_indicator_dataframe(df: pd.DataFrame, indicators: list[str] | tuple[str, ...] | None = None, indicator_params: dict[str, dict[str, Any]] | None = None) -> pd.DataFrame:
    if df is None or df.empty:
        return df

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing_columns:
        raise ValueError(f"K线数据缺少必要列: {missing_columns}")

    result_df = df.copy()
    params_by_indicator = build_indicator_params(indicators, indicator_params)

    for name, params in params_by_indicator.items():
        calculator = INDICATOR_REGISTRY[name]["calculator"]
        result_df = calculator(result_df, **params)

    return result_df


def fetch_indicator_dataframe(
    symbol: str,
    market: str = "AUTO",
    period: str = "day",
    limit: int = 100,
    start_date: str | None = None,
    end_date: str | None = None,
    indicators: list[str] | tuple[str, ...] | None = None,
    indicator_params: dict[str, dict[str, Any]] | None = None,
    df: pd.DataFrame | None = None,
    fq: str = "qfq",
) -> pd.DataFrame | None:
    if df is None:
        resolved_market = infer_market(symbol) if market.upper() == "AUTO" else market.upper()
        fetch_limit = calculate_required_fetch_limit(limit, indicators=indicators, indicator_params=indicator_params)
        from invest_core.kline_service import fetch_kline_dataframe
        base_df = fetch_kline_dataframe(
            symbol,
            market=resolved_market,
            period=period,
            limit=fetch_limit,
            fq=fq,
        )
        if isinstance(base_df, dict) and "error" in base_df:
            return None
        if base_df is None or base_df.empty:
            return None
    else:
        base_df = df.copy()

    if base_df.empty:
        return base_df

    result_df = build_indicator_dataframe(base_df, indicators=indicators, indicator_params=indicator_params)
    result_df["DateObj"] = pd.to_datetime(result_df["Date"], errors="coerce")

    if start_date:
        result_df = result_df[result_df["DateObj"] >= pd.to_datetime(start_date)]
    if end_date:
        result_df = result_df[result_df["DateObj"] <= pd.to_datetime(end_date)]

    result_df = result_df.drop(columns=["DateObj"]).reset_index(drop=True)

    if len(result_df) > limit:
        result_df = result_df.tail(limit).reset_index(drop=True)

    return result_df
