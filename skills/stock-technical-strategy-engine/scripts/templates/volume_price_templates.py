from __future__ import annotations

import pandas as pd

from templates.base import build_result


def detect_volume_breakout(df: pd.DataFrame, volume_ratio: float = 1.5) -> dict:
    if not {"High", "Close", "Volume"}.issubset(df.columns) or len(df) < 3:
        return build_result("volume-breakout", False, "buy", "缺少量价突破识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    breakout_level = float(prev["High"].max())
    avg_volume = float(prev["Volume"].tail(5).mean())
    matched = float(latest["Close"]) > breakout_level and float(latest["Volume"]) >= avg_volume * volume_ratio
    if not matched:
        return build_result("volume-breakout", False, "buy", "未形成放量突破。")

    return build_result(
        "volume-breakout",
        True,
        "buy",
        "价格突破近五期高点并放量。",
        {
            "breakout_level": round(breakout_level, 4),
            "close": round(float(latest["Close"]), 4),
            "volume_ratio": round(float(latest["Volume"]) / max(avg_volume, 0.001), 4),
        },
    )


def detect_volume_stagnation(df: pd.DataFrame, volume_ratio: float = 1.5) -> dict:
    if not {"Open", "High", "Close", "Volume"}.issubset(df.columns) or len(df) < 3:
        return build_result("volume-stagnation", False, "sell", "缺少放量滞涨识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    avg_volume = float(prev["Volume"].tail(5).mean())
    prev_close = float(prev.iloc[-1]["Close"])
    body = abs(float(latest["Close"]) - float(latest["Open"]))
    upper_shadow = float(latest["High"]) - max(float(latest["Close"]), float(latest["Open"]))
    matched = float(latest["Volume"]) >= avg_volume * volume_ratio and float(latest["Close"]) <= prev_close * 1.01 and upper_shadow >= max(body * 2, 0.01)
    if not matched:
        return build_result("volume-stagnation", False, "sell", "未形成放量滞涨。")

    return build_result(
        "volume-stagnation",
        True,
        "sell",
        "放量但收盘涨幅有限，存在高位滞涨风险。",
        {
            "close": round(float(latest["Close"]), 4),
            "high": round(float(latest["High"]), 4),
            "volume_ratio": round(float(latest["Volume"]) / max(avg_volume, 0.001), 4),
        },
    )


def detect_support_breakdown(df: pd.DataFrame) -> dict:
    if not {"Low", "Close", "Volume", "MA20"}.issubset(df.columns) or len(df) < 5:
        return build_result("support-breakdown", False, "sell", "缺少支撑跌破识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    support = float(prev["Low"].tail(4).min())
    avg_volume = float(prev["Volume"].tail(5).mean())
    matched = (
        float(latest["Close"]) < support
        and float(latest["Close"]) < float(latest["MA20"])
        and float(latest["Volume"]) >= avg_volume * 1.2
    )
    if not matched:
        return build_result("support-breakdown", False, "sell", "未形成支撑位跌破。")

    return build_result(
        "support-breakdown",
        True,
        "sell",
        "价格放量跌破近期支撑并失守 MA20。",
        {
            "support": round(support, 4),
            "close": round(float(latest["Close"]), 4),
            "ma20": round(float(latest["MA20"]), 4),
            "volume_ratio": round(float(latest["Volume"]) / max(avg_volume, 0.001), 4),
        },
    )


def detect_bottom_rebound_with_volume(df: pd.DataFrame, volume_ratio: float = 1.8) -> dict:
    if not {"Open", "High", "Low", "Close", "Volume", "ATR"}.issubset(df.columns) or len(df) < 5:
        return build_result("bottom-rebound-with-volume", False, "buy", "缺少底部放量反弹识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    
    close = float(latest["Close"])
    open_p = float(latest["Open"])
    high = float(latest["High"])
    low = float(latest["Low"])
    volume = float(latest["Volume"])
    atr = float(latest["ATR"])
    
    lookback = min(len(df), 60)
    recent_df = df.tail(lookback)
    recent_high = float(recent_df["High"].max())
    recent_low = float(recent_df["Low"].min())
    price_range = recent_high - recent_low
    
    if price_range == 0:
        in_low_position = True
    else:
        in_low_position = close <= (recent_low + 0.25 * price_range)
        
    platform_vol = df.iloc[:-1].tail(5)
    avg_volume = float(platform_vol["Volume"].mean()) if not platform_vol.empty else volume
    volume_break = volume >= avg_volume * volume_ratio
    
    prev_close = float(df.iloc[-2]["Close"]) if len(df) > 1 else close
    price_increase = (close - prev_close) / max(prev_close, 0.001) * 100
    is_rebound_candle = close > open_p and price_increase >= 1.5
    
    matched = in_low_position and volume_break and is_rebound_candle
    
    if not matched:
        return build_result("bottom-rebound-with-volume", False, "buy", "未形成底部爆量反弹。")
        
    return build_result(
        "bottom-rebound-with-volume",
        True,
        "buy",
        "股价在阶段性低位爆出显著巨量并收阳反弹，显示有大资金见底建仓。",
        {
            "close": round(close, 4),
            "volume_ratio": round(volume / max(avg_volume, 0.001), 4),
            "price_increase_pct": round(price_increase, 2),
            "recent_low": round(recent_low, 4),
            "recent_high": round(recent_high, 4),
            "entry_range": [round(close - 0.3 * atr, 4), round(close + 0.2 * atr, 4)],
            "stop_loss_range": [round(low - 0.1 * atr, 4), round(low, 4)],
            "target_range": [round(close + 1.8 * atr, 4), round(close + 3.0 * atr, 4)],
        }
    )


def detect_unusual_turnover(df: pd.DataFrame) -> dict:
    if not {"Open", "High", "Low", "Close", "Volume", "ATR"}.issubset(df.columns) or len(df) < 6:
        return build_result("unusual-turnover", False, "buy", "缺少换手率异常识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    
    close = float(latest["Close"])
    open_p = float(latest["Open"])
    high = float(latest["High"])
    low = float(latest["Low"])
    volume = float(latest["Volume"])
    atr = float(latest["ATR"])
    
    lookback = min(len(prev), 20)
    platform_vol = prev["Volume"].tail(lookback)
    avg_volume = float(platform_vol.mean())
    std_volume = float(platform_vol.std())
    
    if std_volume == 0:
        std_volume = 0.001

    prev_close = float(prev.iloc[-1]["Close"])
    price_change = (close - prev_close) / max(prev_close, 0.001) * 100
    
    is_high_volume = (volume >= avg_volume * 2.5) or ((volume - avg_volume) / std_volume >= 3.0)
    is_low_volume = volume <= avg_volume * 0.20
    
    if is_high_volume:
        if close > open_p and price_change >= 0.5:
            return build_result(
                "unusual-turnover",
                True,
                "buy",
                "主力资金强力建仓/拉升，成交量呈异常换手放大，多头趋势猛烈爆发。",
                {
                    "close": round(close, 4),
                    "volume_ratio": round(volume / max(avg_volume, 0.001), 4),
                    "z_score": round((volume - avg_volume) / std_volume, 4),
                    "price_change_pct": round(price_change, 2),
                    "type": "high_volume_up",
                    "entry_range": [round(close - 0.2 * atr, 4), round(close + 0.1 * atr, 4)],
                    "stop_loss_range": [round(low - 0.2 * atr, 4), round(low, 4)],
                    "target_range": [round(close + 1.5 * atr, 4), round(close + 2.5 * atr, 4)],
                }
            )
        elif close < open_p and price_change <= -0.5:
            return build_result(
                "unusual-turnover",
                True,
                "sell",
                "筹码高位松动或恐慌性砸盘，成交量呈异常换手放大，跌势动能猛烈。",
                {
                    "close": round(close, 4),
                    "volume_ratio": round(volume / max(avg_volume, 0.001), 4),
                    "z_score": round((volume - avg_volume) / std_volume, 4),
                    "price_change_pct": round(price_change, 2),
                    "type": "high_volume_down",
                    "entry_range": [round(close - 0.1 * atr, 4), round(close + 0.2 * atr, 4)],
                    "stop_loss_range": [round(high - 0.1 * atr, 4), round(high + 0.1 * atr, 4)],
                    "target_range": [round(close - 2.5 * atr, 4), round(close - 1.5 * atr, 4)],
                }
            )
            
    if is_low_volume:
        return build_result(
            "unusual-turnover",
            True,
            "buy",
            "缩量至极致（地量水平），代表抛盘几近枯竭或主力洗盘至极限，短线变盘在即。",
            {
                "close": round(close, 4),
                "volume_ratio": round(volume / max(avg_volume, 0.001), 4),
                "type": "low_volume_extreme",
                "entry_range": [round(close - 0.2 * atr, 4), round(close + 0.1 * atr, 4)],
                "stop_loss_range": [round(low - 0.1 * atr, 4), round(low, 4)],
                "target_range": [round(close + 1.2 * atr, 4), round(close + 2.0 * atr, 4)],
            }
        )
        
    return build_result("unusual-turnover", False, "buy", "成交量换手处于正常范围。")


def detect_volume_price_divergence(df: pd.DataFrame) -> dict:
    if not {"High", "Low", "Close", "Volume", "ATR"}.issubset(df.columns) or len(df) < 11:
        return build_result("volume-price-divergence", False, "sell", "缺少量价背离识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    
    close = float(latest["Close"])
    volume = float(latest["Volume"])
    atr = float(latest["ATR"])
    
    prev_10 = prev.tail(10)
    max_close_10 = float(prev_10["Close"].max())
    min_close_10 = float(prev_10["Close"].min())
    
    avg_volume_5 = float(prev["Volume"].tail(5).mean())
    
    bearish_div = close > max_close_10 and volume < avg_volume_5 * 0.75
    bullish_div = close < min_close_10 and volume < avg_volume_5 * 0.70
    
    if bearish_div:
        return build_result(
            "volume-price-divergence",
            True,
            "sell",
            "价格刷新近 10 日新高，但量能显著萎缩（无量拉高），呈现典型量价顶背离特征，上涨动能衰竭。",
            {
                "close": round(close, 4),
                "previous_max_close": round(max_close_10, 4),
                "volume_ratio": round(volume / max(avg_volume_5, 0.001), 4),
                "type": "bearish_divergence",
                "entry_range": [round(close - 0.1 * atr, 4), round(close + 0.2 * atr, 4)],
                "stop_loss_range": [round(close + 0.5 * atr, 4), round(close + 0.8 * atr, 4)],
                "target_range": [round(close - 2.5 * atr, 4), round(close - 1.5 * atr, 4)],
            }
        )
    elif bullish_div:
        return build_result(
            "volume-price-divergence",
            True,
            "buy",
            "价格刷新近 10 日新低，但成交量极端萎缩（无量砸盘），呈现典型量价底背离特征，空头抛压衰竭。",
            {
                "close": round(close, 4),
                "previous_min_close": round(min_close_10, 4),
                "volume_ratio": round(volume / max(avg_volume_5, 0.001), 4),
                "type": "bullish_divergence",
                "entry_range": [round(close - 0.2 * atr, 4), round(close + 0.1 * atr, 4)],
                "stop_loss_range": [round(float(latest["Low"]) - 0.1 * atr, 4), round(float(latest["Low"]), 4)],
                "target_range": [round(close + 1.5 * atr, 4), round(close + 2.5 * atr, 4)],
            }
        )
        
    return build_result("volume-price-divergence", False, "sell", "未形成显著量价背离。")


def detect_low_volume_behavior(df: pd.DataFrame) -> dict:
    if not {"Open", "High", "Low", "Close", "Volume", "MA5", "MA20", "ATR"}.issubset(df.columns) or len(df) < 6:
        return build_result("low-volume-behavior", False, "buy", "缺少精细量价行为识别字段。")

    latest = df.iloc[-1]
    prev = df.iloc[:-1]
    
    close = float(latest["Close"])
    ma5 = float(latest["MA5"])
    ma20 = float(latest["MA20"])
    volume = float(latest["Volume"])
    atr = float(latest["ATR"])
    
    in_uptrend = close > ma20 and ma5 > ma20
    if not in_uptrend:
        return build_result("low-volume-behavior", False, "buy", "大势背景非上升通道，跳过缩量上涨/下跌细分判定。")
        
    avg_volume_5 = float(prev["Volume"].tail(5).mean())
    is_low_volume = volume < avg_volume_5 * 0.70
    if not is_low_volume:
        return build_result("low-volume-behavior", False, "buy", "最新量能未达到缩量判定标准。")
        
    prev_close = float(prev.iloc[-1]["Close"])
    price_change = (close - prev_close) / max(prev_close, 0.001) * 100
    
    low_volume_up = price_change >= 0.5
    low_volume_down = price_change <= -0.5
    
    if low_volume_up:
        return build_result(
            "low-volume-behavior",
            True,
            "sell",
            "股价在上升通道中无量上涨（缩量上涨），买盘后续力竭，存在假突破或冲高回落赶顶风险。",
            {
                "close": round(close, 4),
                "volume_ratio": round(volume / max(avg_volume_5, 0.001), 4),
                "price_change_pct": round(price_change, 2),
                "type": "low_volume_advance",
                "entry_range": [round(close - 0.1 * atr, 4), round(close + 0.2 * atr, 4)],
                "stop_loss_range": [round(close + 0.5 * atr, 4), round(close + 0.8 * atr, 4)],
                "target_range": [round(close - 2.0 * atr, 4), round(close - 1.2 * atr, 4)],
            }
        )
    elif low_volume_down:
        return build_result(
            "low-volume-behavior",
            True,
            "buy",
            "股价在上升通道中无量回调（缩量下跌），表明主力筹码未动、属洗盘性质的健康回踩。",
            {
                "close": round(close, 4),
                "volume_ratio": round(volume / max(avg_volume_5, 0.001), 4),
                "price_change_pct": round(price_change, 2),
                "type": "low_volume_decline",
                "entry_range": [round(close - 0.2 * atr, 4), round(close + 0.1 * atr, 4)],
                "stop_loss_range": [round(float(latest["Low"]) - 0.1 * atr, 4), round(float(latest["Low"]), 4)],
                "target_range": [round(close + 1.5 * atr, 4), round(close + 2.5 * atr, 4)],
            }
        )
        
    return build_result("low-volume-behavior", False, "buy", "未匹配到显著缩量上涨或缩量下跌。")


def detect_secondary_volume_breakout(df: pd.DataFrame) -> dict:
    if not {"Open", "High", "Low", "Close", "Volume", "ATR"}.issubset(df.columns) or len(df) < 20:
        return build_result("secondary-volume-breakout", False, "buy", "缺少二次放量突破识别字段或样本不足。")

    latest = df.iloc[-1]
    close = float(latest["Close"])
    open_p = float(latest["Open"])
    volume = float(latest["Volume"])
    atr = float(latest["ATR"])
    
    n = len(df)
    spike_idx = -1
    for i in range(n - 16, n - 3):
        if i < 5:
            continue
        vol_i = float(df.iloc[i]["Volume"])
        close_i = float(df.iloc[i]["Close"])
        open_i = float(df.iloc[i]["Open"])
        
        avg_vol_5_i = float(df.iloc[i-5:i]["Volume"].mean())
        prev_close_i = float(df.iloc[i-1]["Close"])
        price_inc_i = (close_i - prev_close_i) / max(prev_close_i, 0.001) * 100
        
        if vol_i >= avg_vol_5_i * 2.0 and close_i > open_i and price_inc_i >= 2.0:
            spike_idx = i
            break
            
    if spike_idx == -1:
        return build_result("secondary-volume-breakout", False, "buy", "过去 15 天内未检测到首次放量突破平台。")
        
    spike_vol = float(df.iloc[spike_idx]["Volume"])
    spike_close = float(df.iloc[spike_idx]["Close"])
    spike_open = float(df.iloc[spike_idx]["Open"])
    spike_mid = (spike_close + spike_open) / 2.0
    
    pullback_valid = True
    max_close_pullback = spike_close
    
    pullback_days = (n - 1) - (spike_idx + 1)
    if pullback_days < 2:
        return build_result("secondary-volume-breakout", False, "buy", "首次异动后整理天数不足，无法判定二次突破。")
        
    for j in range(spike_idx + 1, n - 1):
        vol_j = float(df.iloc[j]["Volume"])
        close_j = float(df.iloc[j]["Close"])
        
        if vol_j >= spike_vol * 0.65 or close_j < spike_mid:
            pullback_valid = False
            break
            
        if close_j > max_close_pullback:
            max_close_pullback = close_j
            
    if not pullback_valid:
        return build_result("secondary-volume-breakout", False, "buy", "首次放量后未能形成良性的缩量蓄势整理结构。")
        
    avg_vol_5_latest = float(df.iloc[n-6:n-1]["Volume"].mean())
    is_secondary_spike = volume >= avg_vol_5_latest * 1.8
    is_breakout = close > max_close_pullback and close > open_p
    
    matched = is_secondary_spike and is_breakout
    
    if not matched:
        return build_result("secondary-volume-breakout", False, "buy", "最新突破量能未达二次放量标准或未打破整理平台高点。")
        
    recent_low = float(df["Low"].tail(5).min())
    
    return build_result(
        "secondary-volume-breakout",
        True,
        "buy",
        "个股经历首次放量拉升突破后，洗盘回踩完美呈现缩量蓄势且不破阳线中线，今日再次巨量拉升突破整理高点，二次放量买点确立！",
        {
            "close": round(close, 4),
            "volume_ratio": round(volume / max(avg_vol_5_latest, 0.001), 4),
            "spike_date": df.iloc[spike_idx]["Date"],
            "entry_range": [round(close - 0.2 * atr, 4), round(close + 0.1 * atr, 4)],
            "stop_loss_range": [round(recent_low - 0.1 * atr, 4), round(recent_low, 4)],
            "target_range": [round(close + 1.8 * atr, 4), round(close + 3.0 * atr, 4)],
        }
    )




