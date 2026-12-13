from __future__ import annotations

import pandas as pd


def ensure_indicator_columns(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()

    if "Close" not in result.columns:
        raise ValueError("DataFrame must contain Close column.")

    if "Volume" not in result.columns:
        result["Volume"] = 0.0
    if "Open" not in result.columns:
        result["Open"] = result["Close"]
    if "High" not in result.columns:
        result["High"] = result["Close"]
    if "Low" not in result.columns:
        result["Low"] = result["Close"]

    if "MA5" not in result.columns:
        result["MA5"] = result["Close"].rolling(5, min_periods=1).mean()
    if "MA20" not in result.columns:
        result["MA20"] = result["Close"].rolling(20, min_periods=1).mean()

    if "DIF" not in result.columns or "DEA" not in result.columns or "MACD" not in result.columns:
        ema_fast = result["Close"].ewm(span=12, adjust=False).mean()
        ema_slow = result["Close"].ewm(span=26, adjust=False).mean()
        result["DIF"] = ema_fast - ema_slow
        result["DEA"] = result["DIF"].ewm(span=9, adjust=False).mean()
        result["MACD"] = (result["DIF"] - result["DEA"]) * 2

    if "ATR" not in result.columns:
        previous_close = result["Close"].shift(1).fillna(result["Close"])
        true_range = pd.concat(
            [
                result["High"] - result["Low"],
                (result["High"] - previous_close).abs(),
                (result["Low"] - previous_close).abs(),
            ],
            axis=1,
        ).max(axis=1)
        result["ATR"] = true_range.rolling(14, min_periods=1).mean()

    if "RSI6" not in result.columns:
        delta = result["Close"].diff(1)
        up = delta.clip(lower=0)
        down = -1 * delta.clip(upper=0)
        roll_up = up.ewm(alpha=1/6, adjust=False).mean()
        roll_down = down.ewm(alpha=1/6, adjust=False).mean()
        rs = roll_up / roll_down.replace(0, 1e-10)
        result["RSI6"] = (100.0 - (100.0 / (1.0 + rs))).fillna(100.0).round(2)

    if "K" not in result.columns or "D" not in result.columns or "J" not in result.columns:
        low_n = result["Low"].rolling(window=9, min_periods=1).min()
        high_n = result["High"].rolling(window=9, min_periods=1).max()
        rsv = (result["Close"] - low_n) / (high_n - low_n + 1e-10) * 100
        rsv = rsv.fillna(50)
        k = rsv.ewm(alpha=1/3, adjust=False).mean()
        d = k.ewm(alpha=1/3, adjust=False).mean()
        result["K"] = k.round(3)
        result["D"] = d.round(3)
        result["J"] = (3 * k - 2 * d).round(3)

    return result.ffill().bfill()


def build_result(template: str, matched: bool, bias: str, reason: str, evidence: dict | None = None) -> dict:
    return {
        "template": template,
        "matched": matched,
        "bias": bias,
        "reason": reason,
        "evidence": evidence or {},
    }


def find_local_extrema(series: pd.Series, mode: str, window: int = 1) -> list[int]:
    """
    寻找局部极值点。
    为了去噪，引入 window 约束（默认极值点左右各 window 范围内该点必须是极值）。
    同时保持向前兼容，如果数据太短，自动把 window 缩减。
    """
    if len(series) < 2 * window + 1:
        window = max(1, (len(series) - 1) // 2)

    if len(series) < 3:
        return []

    indices: list[int] = []
    for idx in range(window, len(series) - window):
        val = series.iloc[idx]
        left_window = series.iloc[idx - window : idx]
        right_window = series.iloc[idx + 1 : idx + window + 1]
        
        if mode == "low":
            if val <= left_window.min() and val <= right_window.min():
                indices.append(idx)
        elif mode == "high":
            if val >= left_window.max() and val >= right_window.max():
                indices.append(idx)
    return indices
