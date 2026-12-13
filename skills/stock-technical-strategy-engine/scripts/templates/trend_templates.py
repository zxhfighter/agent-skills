from __future__ import annotations

import pandas as pd

from templates.base import build_result


def detect_520_strategy(df: pd.DataFrame, tolerance: float = 0.02) -> dict:
    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else latest
    ma5 = float(latest["MA5"])
    ma20 = float(latest["MA20"])
    price = float(latest["Close"])
    atr = float(latest["ATR"])

    matched = ma5 > ma20 and float(prev["MA20"]) <= ma20 and abs(price - ma5) / max(ma5, 0.001) <= tolerance and price >= ma20
    if not matched:
        return build_result("strategy-520-pullback", False, "buy", "MA5/MA20 结构或回踩位置不满足。")

    return build_result(
        "strategy-520-pullback",
        True,
        "buy",
        "MA5 上穿并站稳 MA20，最新收盘回踩 MA5 附近。",
        {
            "close": round(price, 4),
            "ma5": round(ma5, 4),
            "ma20": round(ma20, 4),
            "entry_range": [round(ma5 - 0.5 * atr, 4), round(ma5 + 0.3 * atr, 4)],
            "stop_loss_range": [round(ma20 - 1.2 * atr, 4), round(ma20 - 0.8 * atr, 4)],
            "target_range": [round(price + 2.0 * atr, 4), round(price + 3.0 * atr, 4)],
        },
    )


def detect_low_volume_pullback(df: pd.DataFrame) -> dict:
    if not {"Close", "Low", "Volume", "MA20"}.issubset(df.columns) or len(df) < 3:
        return build_result("low-volume-pullback", False, "buy", "缺少缩量回踩识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    avg_volume = float(prev["Volume"].tail(5).mean())
    matched = (
        float(latest["Volume"]) < avg_volume * 0.7
        and float(latest["Close"]) < float(prev.iloc[-1]["Close"])
        and float(latest["Low"]) >= float(latest["MA20"])
        and float(prev.iloc[-1]["Close"]) > float(prev.iloc[0]["Close"])
    )
    if not matched:
        return build_result("low-volume-pullback", False, "buy", "未形成缩量回踩。")

    return build_result(
        "low-volume-pullback",
        True,
        "buy",
        "上升趋势中缩量回踩 MA20 上方。",
        {
            "close": round(float(latest["Close"]), 4),
            "ma20": round(float(latest["MA20"]), 4),
            "volume_ratio": round(float(latest["Volume"]) / max(avg_volume, 0.001), 4),
        },
    )


def detect_low_volume_new_high(df: pd.DataFrame) -> dict:
    if not {"High", "Close", "Volume", "MA5", "MA20"}.issubset(df.columns) or len(df) < 5:
        return build_result("low-volume-new-high", False, "buy", "缺少缩量创新高识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    avg_volume = float(prev["Volume"].tail(5).mean())
    prev_high = float(prev["High"].max())
    matched = (
        float(latest["Close"]) > prev_high
        and float(latest["Volume"]) <= avg_volume * 0.8
        and float(latest["Close"]) > float(latest["MA5"]) > float(latest["MA20"])
    )
    if not matched:
        return build_result("low-volume-new-high", False, "buy", "未形成缩量创新高。")

    return build_result(
        "low-volume-new-high",
        True,
        "buy",
        "趋势保持上行，价格创新高但量能未失控。",
        {
            "previous_high": round(prev_high, 4),
            "close": round(float(latest["Close"]), 4),
            "volume_ratio": round(float(latest["Volume"]) / max(avg_volume, 0.001), 4),
        },
    )


def detect_ma20_below_reversal(df: pd.DataFrame) -> dict:
    if not {"Open", "High", "Low", "Close", "MA5", "MA20", "DIF", "DEA", "K", "D", "ATR"}.issubset(df.columns) or len(df) < 5:
        return build_result("ma20-below-reversal", False, "buy", "缺少均线下方反转识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    
    close = float(latest["Close"])
    ma5 = float(latest["MA5"])
    ma20 = float(latest["MA20"])
    dif = float(latest["DIF"])
    dea = float(latest["DEA"])
    k = float(latest["K"])
    d = float(latest["D"])
    atr = float(latest["ATR"])
    
    under_ma20 = close < ma20 and ma5 < ma20
    above_ma5 = close > ma5 and float(df.iloc[-2]["Close"]) > float(df.iloc[-2]["MA5"])
    
    hist = (dif - dea) * 2
    hist_p1 = (float(df.iloc[-2]["DIF"]) - float(df.iloc[-2]["DEA"])) * 2
    hist_p2 = (float(df.iloc[-3]["DIF"]) - float(df.iloc[-3]["DEA"])) * 2
    macd_shortening = hist < 0 and hist > hist_p1 and hist_p1 > hist_p2
    
    k_prev = float(df.iloc[-2]["K"])
    d_prev = float(df.iloc[-2]["D"])
    kdj_cross = k > d and k_prev <= d_prev and k < 40.0
    
    matched = under_ma20 and above_ma5 and (macd_shortening or kdj_cross)
    
    if not matched:
        return build_result("ma20-below-reversal", False, "buy", "未满足均线下方拐点反转。")
        
    recent_low = float(df["Low"].tail(5).min())
    
    return build_result(
        "ma20-below-reversal",
        True,
        "buy",
        "股价在 MA20 均线下方受到大趋势压制，但短期连续收在 5 日线上方，且 MACD 绿柱缩短或 KDJ 低位金叉，小周期拐点已现。",
        {
            "close": round(close, 4),
            "ma5": round(ma5, 4),
            "ma20": round(ma20, 4),
            "macd_hist": round(hist, 4),
            "kdj_k": round(k, 2),
            "kdj_d": round(d, 2),
            "entry_range": [round(close - 0.2 * atr, 4), round(close + 0.1 * atr, 4)],
            "stop_loss_range": [round(recent_low - 0.2 * atr, 4), round(recent_low, 4)],
            "target_range": [round(ma20 - 0.3 * atr, 4), round(ma20, 4)],
        }
    )

