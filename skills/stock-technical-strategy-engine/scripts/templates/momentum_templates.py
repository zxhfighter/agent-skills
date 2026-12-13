from __future__ import annotations

import pandas as pd

from templates.base import build_result, find_local_extrema


def detect_macd_bullish_divergence(df: pd.DataFrame) -> dict:
    if not {"Low", "Close", "DIF"}.issubset(df.columns) or len(df) < 4:
        return build_result("macd-bullish-divergence", False, "buy", "数据不足，无法识别 MACD 底背离。")

    lows = find_local_extrema(df["Low"], "low")
    if len(lows) < 2:
        return build_result("macd-bullish-divergence", False, "buy", "未识别到两个低点。")

    first, second = lows[-2], lows[-1]
    price_low1 = float(df["Low"].iloc[first])
    price_low2 = float(df["Low"].iloc[second])
    dif1 = float(df["DIF"].iloc[first])
    dif2 = float(df["DIF"].iloc[second])

    matched = price_low2 < price_low1 and dif2 > dif1 and float(df["Close"].iloc[-1]) > float(df["Close"].iloc[second])
    if not matched:
        return build_result("macd-bullish-divergence", False, "buy", "未形成 MACD 底背离。")

    return build_result(
        "macd-bullish-divergence",
        True,
        "buy",
        "价格创新低附近，但 DIF 未同步走弱，形成底背离。",
        {
            "price_low1": round(price_low1, 4),
            "price_low2": round(price_low2, 4),
            "dif1": round(dif1, 4),
            "dif2": round(dif2, 4),
        },
    )


def detect_macd_bearish_divergence(df: pd.DataFrame) -> dict:
    if not {"High", "Close", "DIF"}.issubset(df.columns) or len(df) < 4:
        return build_result("macd-bearish-divergence", False, "sell", "数据不足，无法识别 MACD 顶背离。")

    highs = find_local_extrema(df["High"], "high")
    if len(highs) < 2:
        return build_result("macd-bearish-divergence", False, "sell", "未识别到两个高点。")

    first, second = highs[-2], highs[-1]
    price_high1 = float(df["High"].iloc[first])
    price_high2 = float(df["High"].iloc[second])
    dif1 = float(df["DIF"].iloc[first])
    dif2 = float(df["DIF"].iloc[second])

    matched = price_high2 > price_high1 and dif2 < dif1 and float(df["Close"].iloc[-1]) < float(df["Close"].iloc[second])
    if not matched:
        return build_result("macd-bearish-divergence", False, "sell", "未形成 MACD 顶背离。")

    return build_result(
        "macd-bearish-divergence",
        True,
        "sell",
        "价格再创新高附近，但 DIF 未同步走强，形成顶背离。",
        {
            "price_high1": round(price_high1, 4),
            "price_high2": round(price_high2, 4),
            "dif1": round(dif1, 4),
            "dif2": round(dif2, 4),
        },
    )


def detect_oversold_rebound(df: pd.DataFrame) -> dict:
    if not {"Close", "High", "Low", "Volume", "MA20", "RSI6", "J", "ATR"}.issubset(df.columns) or len(df) < 2:
        return build_result("oversold-rebound", False, "buy", "缺少超跌反弹识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[-2]
    
    close = float(latest["Close"])
    open_p = float(latest["Open"])
    high = float(latest["High"])
    low = float(latest["Low"])
    ma20 = float(latest["MA20"])
    rsi6 = float(latest["RSI6"])
    kdj_j = float(latest["J"])
    atr = float(latest["ATR"])
    
    bias20 = (close - ma20) / max(ma20, 0.001) * 100
    oversold = rsi6 <= 20.0 or kdj_j <= 0.0
    prev_close = float(prev["Close"])
    stabilized = close > open_p and close >= prev_close * 0.99
    
    matched = bias20 <= -8.0 and oversold and stabilized
    
    if not matched:
        return build_result("oversold-rebound", False, "buy", "未满足超跌反弹条件。")
        
    return build_result(
        "oversold-rebound",
        True,
        "buy",
        "连续超跌技术指标严重超卖后首次收阳企稳，产生技术性超跌反抽动能。",
        {
            "close": round(close, 4),
            "bias20": round(bias20, 2),
            "rsi6": round(rsi6, 2),
            "kdj_j": round(kdj_j, 2),
            "entry_range": [round(close - 0.4 * atr, 4), round(close + 0.2 * atr, 4)],
            "stop_loss_range": [round(low - 0.2 * atr, 4), round(low, 4)],
            "target_range": [round(close + 1.2 * atr, 4), round(ma20, 4)],
        }
    )
