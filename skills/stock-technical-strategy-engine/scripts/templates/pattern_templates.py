from __future__ import annotations

import pandas as pd

from templates.base import build_result, find_local_extrema


def detect_double_bottom(df: pd.DataFrame, tolerance: float = 0.03) -> dict:
    if len(df) < 6:
        return build_result("double-bottom-breakout", False, "buy", "数据不足，无法识别双底。")

    # 动态极值窗口自适应
    extrema_window = 3 if len(df) >= 20 else 1
    lows = find_local_extrema(df["Low"], "low", window=extrema_window)
    if len(lows) < 2:
        return build_result("double-bottom-breakout", False, "buy", "未识别到两个低点。")

    first, second = lows[-2], lows[-1]
    low1 = float(df["Low"].iloc[first])
    low2 = float(df["Low"].iloc[second])
    if abs(low1 - low2) / max(low1, 0.001) > tolerance:
        return build_result("double-bottom-breakout", False, "buy", "两个低点偏差过大。")

    # 验证时间跨度
    days_apart = second - first
    req_days = 5 if len(df) >= 20 else 3
    if days_apart < req_days:
        return build_result("double-bottom-breakout", False, "buy", f"两个低点间距过近 ({days_apart} 天)，不满足跨度要求。")

    # 验证中间反弹高度
    neckline = float(df["High"].iloc[first:second + 1].max())
    rebound_ratio = (neckline - min(low1, low2)) / max(min(low1, low2), 0.001)
    req_rebound = 0.02 if len(df) >= 20 else 0.005
    if rebound_ratio < req_rebound:
        return build_result("double-bottom-breakout", False, "buy", f"两个低点之间的反弹幅度过小 ({round(rebound_ratio*100, 2)}%)。")

    latest_close = float(df["Close"].iloc[-1])
    if latest_close <= neckline:
        return build_result("double-bottom-breakout", False, "buy", "尚未突破颈线。")

    atr = float(df["ATR"].iloc[-1]) if "ATR" in df.columns else 0.03 * neckline

    return build_result(
        "double-bottom-breakout",
        True,
        "buy",
        "两个低点接近，最新收盘突破双底颈线。",
        {
            "low1": round(low1, 4),
            "low2": round(low2, 4),
            "neckline": round(neckline, 4),
            "close": round(latest_close, 4),
            "entry_range": [round(neckline, 4), round(neckline + 0.3 * atr, 4)],
            "stop_loss_range": [round(min(low1, low2) - 0.5 * atr, 4), round(min(low1, low2), 4)],
            "target_range": [round(neckline + 1.0 * (neckline - min(low1, low2)), 4), round(neckline + 1.5 * (neckline - min(low1, low2)), 4)],
        },
    )


def detect_double_top(df: pd.DataFrame, tolerance: float = 0.03) -> dict:
    if len(df) < 6:
        return build_result("double-top-breakdown", False, "sell", "数据不足，无法识别双顶。")

    # 动态极值窗口自适应
    extrema_window = 3 if len(df) >= 20 else 1
    highs = find_local_extrema(df["High"], "high", window=extrema_window)
    if len(highs) < 2:
        return build_result("double-top-breakdown", False, "sell", "未识别到两个高点。")

    first, second = highs[-2], highs[-1]
    high1 = float(df["High"].iloc[first])
    high2 = float(df["High"].iloc[second])
    if abs(high1 - high2) / max(high1, 0.001) > tolerance:
        return build_result("double-top-breakdown", False, "sell", "两个高点偏差过大。")

    # 验证时间跨度
    days_apart = second - first
    req_days = 5 if len(df) >= 20 else 3
    if days_apart < req_days:
        return build_result("double-top-breakdown", False, "sell", f"两个高点间距过近 ({days_apart} 天)，不满足跨度要求。")

    # 验证中间回落幅度
    neckline = float(df["Low"].iloc[first:second + 1].min())
    drop_ratio = (max(high1, high2) - neckline) / max(max(high1, high2), 0.001)
    req_drop = 0.02 if len(df) >= 20 else 0.005
    if drop_ratio < req_drop:
        return build_result("double-top-breakdown", False, "sell", f"两个高点之间的回落幅度过小 ({round(drop_ratio*100, 2)}%)。")

    latest_close = float(df["Close"].iloc[-1])
    if latest_close >= neckline:
        return build_result("double-top-breakdown", False, "sell", "尚未跌破双顶颈线。")

    atr = float(df["ATR"].iloc[-1]) if "ATR" in df.columns else 0.03 * neckline

    return build_result(
        "double-top-breakdown",
        True,
        "sell",
        "两个高点接近，最新收盘跌破双顶颈线。",
        {
            "high1": round(high1, 4),
            "high2": round(high2, 4),
            "neckline": round(neckline, 4),
            "close": round(latest_close, 4),
            "entry_range": [round(neckline - 0.3 * atr, 4), round(neckline, 4)],
            "stop_loss_range": [round(max(high1, high2), 4), round(max(high1, high2) + 0.5 * atr, 4)],
            "target_range": [round(neckline - 1.5 * (max(high1, high2) - neckline), 4), round(neckline - 1.0 * (max(high1, high2) - neckline), 4)],
        },
    )


def detect_platform_breakout(df: pd.DataFrame, range_tolerance: float = 0.04) -> dict:
    if not {"High", "Low", "Close", "Volume"}.issubset(df.columns) or len(df) < 5:
        return build_result("platform-breakout", False, "buy", "缺少平台突破识别字段。")

    latest = df.iloc[-1]
    platform = df.iloc[:-1].tail(5)
    platform_high = float(platform["High"].max())
    platform_low = float(platform["Low"].min())
    avg_volume = float(platform["Volume"].mean())
    range_ratio = (platform_high - platform_low) / max(platform_low, 0.001)
    matched = (
        range_ratio <= range_tolerance
        and float(latest["Close"]) > platform_high
        and float(latest["Volume"]) >= avg_volume * 1.15
    )
    if not matched:
        return build_result("platform-breakout", False, "buy", "未形成有效平台突破。")

    return build_result(
        "platform-breakout",
        True,
        "buy",
        "价格在窄幅平台整理后放量突破上沿。",
        {
            "platform_high": round(platform_high, 4),
            "platform_low": round(platform_low, 4),
            "close": round(float(latest["Close"]), 4),
            "volume_ratio": round(float(latest["Volume"]) / max(avg_volume, 0.001), 4),
        },
    )


def detect_hammer_reversal(df: pd.DataFrame) -> dict:
    if not {"Open", "High", "Low", "Close", "Volume"}.issubset(df.columns) or len(df) < 3:
        return build_result("hammer-reversal", False, "buy", "缺少锤头止跌识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    body = abs(float(latest["Close"]) - float(latest["Open"]))
    
    # 动态实体底限，防止除以 0：取价格的 0.05% 或 0.01 中的较大者
    body_floor = max(0.0005 * float(latest["Close"]), 0.01)
    body_for_ratio = max(body, body_floor)
    
    lower_shadow = min(float(latest["Open"]), float(latest["Close"])) - float(latest["Low"])
    upper_shadow = float(latest["High"]) - max(float(latest["Open"]), float(latest["Close"]))
    downtrend = float(prev.iloc[-1]["Close"]) < float(prev.iloc[0]["Close"])
    
    matched = (
        downtrend
        and lower_shadow >= body_for_ratio * 2.0
        and upper_shadow <= max(body_for_ratio * 3.0, lower_shadow * 0.25)
        and float(latest["Close"]) >= float(latest["Low"]) + (float(latest["High"]) - float(latest["Low"])) * 0.6
    )
    if not matched:
        return build_result("hammer-reversal", False, "buy", "未形成锤头止跌。")

    atr = float(df["ATR"].iloc[-1]) if "ATR" in df.columns else 0.03 * float(latest["Close"])

    return build_result(
        "hammer-reversal",
        True,
        "buy",
        "下跌后出现长下影锤头，显示买盘承接。",
        {
            "close": round(float(latest["Close"]), 4),
            "low": round(float(latest["Low"]), 4),
            "shadow_body_ratio": round(lower_shadow / body_for_ratio, 4),
            "entry_range": [round(float(latest["Close"]) - 0.2 * atr, 4), round(float(latest["Close"]) + 0.1 * atr, 4)],
            "stop_loss_range": [round(float(latest["Low"]) - 0.3 * atr, 4), round(float(latest["Low"]), 4)],
            "target_range": [round(float(latest["Close"]) + 2.0 * atr, 4), round(float(latest["Close"]) + 3.0 * atr, 4)],
        },
    )


def detect_bullish_engulfing_reversal(df: pd.DataFrame) -> dict:
    if not {"Open", "Close", "High", "Low", "Volume"}.issubset(df.columns) or len(df) < 2:
        return build_result("bullish-engulfing-reversal", False, "buy", "缺少看涨吞没识别字段。")

    previous = df.iloc[-2]
    latest = df.iloc[-1]
    prior_down = len(df) < 3 or float(previous["Close"]) < float(df.iloc[0]["Close"])
    previous_bearish = float(previous["Close"]) < float(previous["Open"])
    latest_bullish = float(latest["Close"]) > float(latest["Open"])
    engulfed = float(latest["Open"]) <= float(previous["Close"]) and float(latest["Close"]) >= float(previous["Open"])
    matched = prior_down and previous_bearish and latest_bullish and engulfed
    if not matched:
        return build_result("bullish-engulfing-reversal", False, "buy", "未形成看涨吞没反转。")

    return build_result(
        "bullish-engulfing-reversal",
        True,
        "buy",
        "前一日阴线被最新阳线实体完全吞没，出现止跌反转信号。",
        {
            "previous_open": round(float(previous["Open"]), 4),
            "previous_close": round(float(previous["Close"]), 4),
            "latest_open": round(float(latest["Open"]), 4),
            "latest_close": round(float(latest["Close"]), 4),
        },
    )
