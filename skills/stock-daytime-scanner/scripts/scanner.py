#!/usr/bin/env python3
"""
scanning-daytime-t0-signals: 盘中 T+0 信号自动扫描器
基于 5 分钟 K 线的 CCI、MACD、量价形态多维度共振信号检测
"""
import sys
import os
import json
import time
import argparse
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo


def check_dependencies() -> None:
    """防御性依赖检查——脚本第一件事就是确认环境就绪"""
    missing = []
    try:
        import requests  # noqa: F401
    except ImportError:
        missing.append("requests>=2.28.0")
    if missing:
        print(f"❌ 缺少依赖: {', '.join(missing)}")
        print("HINT: 运行 `uv sync` 或 `uv add requests` 安装依赖。")
        sys.exit(1)


check_dependencies()  # 在任何业务代码之前执行
import requests  # noqa: E402（check_dependencies 确认后再导入）



# ──────────────────────────── 数据获取层 ────────────────────────────

SINA_HEADERS = {
    "Referer": "https://finance.sina.com.cn/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36"
}

SINA_HQ_URL = "https://hq.sinajs.cn"
SINA_HQ_HEADERS = {
    "Referer": "https://finance.sina.com.cn/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36"
}


def _to_sina_symbol(symbol: str, market: str = "AUTO") -> str:
    """将股票代码转换为新浪财经格式（sz002050 / sh600519）"""
    s = symbol.strip().lower()
    if market.upper() == "HK":
        return f"hk{s.zfill(5)}"
    # A股自动推断
    if s.startswith(("sh", "sz")):
        return s
    if s.startswith(("6",)):
        return f"sh{s}"
    return f"sz{s}"


def _to_tencent_symbol(symbol: str, market: str = "AUTO") -> str:
    """将股票代码转换为腾讯行情格式"""
    s = symbol.strip()
    if market.upper() == "HK":
        return f"hk{s.zfill(5)}"
    if s.upper().startswith(("SH", "SZ")):
        return s.lower()
    if s.startswith("6"):
        return f"sh{s}"
    return f"sz{s}"


def fetch_minute_kline(symbol: str, market: str = "AUTO", scale: int = 5, datalen: int = 60, max_retries: int = 3) -> list:
    """
    从新浪财经拉取分钟级 K 线数据（含重试，防 456 限流）

    Args:
        symbol: 股票代码（如 002050, 600519）
        market: 市场类型 CN/HK/AUTO
        scale: 分钟周期（5/15）
        datalen: 获取条数
        max_retries: 最大重试次数

    Returns:
        K 线列表，每条包含 day/open/high/low/close/volume
    """
    sina_sym = _to_sina_symbol(symbol, market)
    url = (
        f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php"
        f"/CN_MarketData.getKLineData?symbol={sina_sym}&scale={scale}&datalen={datalen}"
    )
    for attempt in range(max_retries):
        try:
            if attempt > 0:
                time.sleep(2 ** attempt)  # 指数退避：1s, 2s, 4s
            resp = requests.get(url, headers=SINA_HEADERS, timeout=10)
            if resp.status_code == 456:
                print(f"  ⚠️ 新浪接口限流 ({symbol})，{2**(attempt+1)}s 后重试...", flush=True)
                continue
            resp.raise_for_status()
            data = json.loads(resp.text)
            if not isinstance(data, list):
                return []
            return data
        except Exception as e:
            if attempt == max_retries - 1:
                print(f"  ⚠️ 分钟K线获取失败 ({symbol}): {e}", flush=True)
    return []


def fetch_realtime_quote(symbol: str, market: str = "AUTO") -> dict:
    """
    从新浪 hq.sinajs.cn 拉取实时报价并计算分时均价（VWAP = 成交额 / 成交量）

    新浪格式字段（逗号分隔）：
    [0]名称 [1]今开 [2]昨收 [3]现价 [4]最高 [5]最低 [6]买一 [7]卖一
    [8]成交量(股) [9]成交额(元) [10]-[19] 买卖五档 ...
    """
    sina_sym = _to_sina_symbol(symbol, market)
    url = f"{SINA_HQ_URL}/list={sina_sym}"
    try:
        resp = requests.get(url, headers=SINA_HQ_HEADERS, timeout=5)
        resp.encoding = "gbk"
        resp.raise_for_status()
        text = resp.text.strip()
        for line in text.split("\n"):
            if "=" not in line or '""' in line:
                continue
            val = line.split("=")[1].strip().strip('"').strip(";")
            parts = val.split(",")
            if len(parts) < 10:
                continue
            name = parts[0]
            open_p = float(parts[1]) if parts[1] else 0.0
            prev_close = float(parts[2]) if parts[2] else 0.0
            current = float(parts[3]) if parts[3] else 0.0
            high = float(parts[4]) if parts[4] else 0.0
            low = float(parts[5]) if parts[5] else 0.0
            volume = float(parts[8]) if parts[8] else 0.0   # 成交量（股）
            turnover = float(parts[9]) if parts[9] else 0.0  # 成交额（元）
            # 分时均价（VWAP）= 成交额 / 成交量
            vwap = turnover / volume if volume > 0 else 0.0
            return {
                "name": name,
                "current": current,
                "prev_close": prev_close,
                "open": open_p,
                "high": high,
                "low": low,
                "volume": volume,
                "vwap": vwap,
            }
    except Exception as e:
        print(f"  ⚠️ 实时行情获取失败 ({symbol}): {e}", flush=True)
    return {}


# ──────────────────────────── 指标计算层 ────────────────────────────

def _ema(data: list, period: int) -> list:
    """指数移动平均（EMA）"""
    result = []
    k = 2.0 / (period + 1)
    for i, val in enumerate(data):
        if i == 0:
            result.append(val)
        else:
            result.append(val * k + result[-1] * (1 - k))
    return result


def calc_cci(highs: list, lows: list, closes: list, period: int = 14) -> list:
    """
    计算 CCI（顺势指标）

    公式: CCI = (TP - MA_TP) / (0.015 * MeanDev)
    TP = (High + Low + Close) / 3
    """
    tps = [(h + l + c) / 3.0 for h, l, c in zip(highs, lows, closes)]
    result = []
    for i in range(len(tps)):
        if i < period - 1:
            result.append(None)
            continue
        window = tps[i - period + 1: i + 1]
        ma = sum(window) / period
        mean_dev = sum(abs(x - ma) for x in window) / period
        if mean_dev == 0:
            result.append(0.0)
        else:
            result.append((tps[i] - ma) / (0.015 * mean_dev))
    return result


def calc_macd(closes: list, fast: int = 12, slow: int = 26, signal: int = 9):
    """
    计算 MACD (DIF, DEA, MACD 柱)

    Returns:
        (dif_list, dea_list, histogram_list)
    """
    ema_fast = _ema(closes, fast)
    ema_slow = _ema(closes, slow)
    dif = [f - s for f, s in zip(ema_fast, ema_slow)]
    dea = _ema(dif, signal)
    hist = [(d - e) * 2 for d, e in zip(dif, dea)]
    return dif, dea, hist


def calc_vwap_deviation(current: float, vwap: float) -> float:
    """计算当前价格与分时均价（VWAP）的偏离度"""
    if vwap <= 0:
        return 0.0
    return (current - vwap) / vwap * 100.0


# ──────────────────────────── 信号检测层 ────────────────────────────

def detect_hammer(candles: list, lookback: int = 3) -> dict:
    """
    检测最新 K 线是否为锤头线（长下影反转）

    条件:
    1. 下影线长度 >= 实体长度 * 2
    2. 上影线 < 实体长度 * 0.5
    3. 出现在局部低点（比前N根K线的收盘价低）
    """
    if len(candles) < lookback + 1:
        return {}
    c = candles[-1]
    body = abs(float(c["close"]) - float(c["open"]))
    lower_shadow = min(float(c["close"]), float(c["open"])) - float(c["low"])
    upper_shadow = float(c["high"]) - max(float(c["close"]), float(c["open"]))

    if body < 0.001:
        body = 0.001  # 防除零

    is_hammer = (
        lower_shadow >= body * 2.0
        and upper_shadow <= body * 0.5
    )

    # 判断是否出现在低位（当前收盘 < 前 lookback 根K线的平均收盘）
    prev_closes = [float(x["close"]) for x in candles[-(lookback + 1):-1]]
    avg_prev = sum(prev_closes) / len(prev_closes) if prev_closes else 0
    is_low_position = float(c["close"]) < avg_prev

    if is_hammer and is_low_position:
        return {
            "type": "hammer",
            "signal": "buy",
            "desc": f"🔨 锤头线：下影 {lower_shadow:.3f} / 实体 {body:.3f}，超跌反弹信号",
            "candle": c,
        }
    return {}


def detect_shooting_star(candles: list, lookback: int = 3) -> dict:
    """
    检测最新 K 线是否为流星线（长上影反转）

    条件:
    1. 上影线长度 >= 实体长度 * 2
    2. 下影线 < 实体长度 * 0.5
    3. 出现在局部高点
    """
    if len(candles) < lookback + 1:
        return {}
    c = candles[-1]
    body = abs(float(c["close"]) - float(c["open"]))
    upper_shadow = float(c["high"]) - max(float(c["close"]), float(c["open"]))
    lower_shadow = min(float(c["close"]), float(c["open"])) - float(c["low"])

    if body < 0.001:
        body = 0.001

    is_star = (
        upper_shadow >= body * 2.0
        and lower_shadow <= body * 0.5
    )

    prev_closes = [float(x["close"]) for x in candles[-(lookback + 1):-1]]
    avg_prev = sum(prev_closes) / len(prev_closes) if prev_closes else 0
    is_high_position = float(c["close"]) > avg_prev

    if is_star and is_high_position:
        return {
            "type": "shooting_star",
            "signal": "sell",
            "desc": f"☄️ 流星线：上影 {upper_shadow:.3f} / 实体 {body:.3f}，冲高回落信号",
            "candle": c,
        }
    return {}


def detect_w_bottom(candles: list, tolerance: float = 0.005) -> dict:
    """
    检测 W 底形态（双底）

    条件:
    1. 找到两个明显的局部低点
    2. 第二个低点不破第一个低点（容差内）
    3. 第二次探底成交量萎缩（小于第一次）
    4. 最新价格突破颈线（两个低点之间的最高点）
    """
    if len(candles) < 12:
        return {}

    # 扫描局部低点（低于左右各2根K线的低点）
    local_lows = []
    for i in range(2, len(candles) - 2):
        lows = [float(candles[j]["low"]) for j in range(i - 2, i + 3)]
        if float(candles[i]["low"]) == min(lows):
            local_lows.append(i)

    if len(local_lows) < 2:
        return {}

    # 取最近两个低点
    i1, i2 = local_lows[-2], local_lows[-1]
    low1 = float(candles[i1]["low"])
    low2 = float(candles[i2]["low"])
    vol1 = float(candles[i1]["volume"])
    vol2 = float(candles[i2]["volume"])

    # W底条件：第二个低点不破第一个 + 缩量
    low_not_broken = low2 >= low1 * (1 - tolerance)
    volume_shrink = vol2 < vol1 * 0.85

    # 颈线（两个低点之间的最高收盘）
    neckline = max(float(candles[k]["close"]) for k in range(i1, i2 + 1))
    current_close = float(candles[-1]["close"])
    breakout = current_close > neckline

    if low_not_broken and volume_shrink and breakout:
        return {
            "type": "w_bottom",
            "signal": "buy",
            "desc": f"📈 W底突破：底1={low1:.3f} 底2={low2:.3f}，颈线={neckline:.3f}，当前={current_close:.3f}，缩量确认",
            "neckline": neckline,
        }
    return {}


def detect_m_top(candles: list, tolerance: float = 0.005) -> dict:
    """
    检测 M 头形态（双顶）

    条件:
    1. 找到两个明显的局部高点
    2. 第二个高点不破第一个高点
    3. 第二次冲高成交量萎缩（缩量二冲）
    4. 最新价格跌破颈线
    """
    if len(candles) < 12:
        return {}

    local_highs = []
    for i in range(2, len(candles) - 2):
        highs = [float(candles[j]["high"]) for j in range(i - 2, i + 3)]
        if float(candles[i]["high"]) == max(highs):
            local_highs.append(i)

    if len(local_highs) < 2:
        return {}

    i1, i2 = local_highs[-2], local_highs[-1]
    high1 = float(candles[i1]["high"])
    high2 = float(candles[i2]["high"])
    vol1 = float(candles[i1]["volume"])
    vol2 = float(candles[i2]["volume"])

    high_not_broken = high2 <= high1 * (1 + tolerance)
    volume_shrink = vol2 < vol1 * 0.85

    neckline = min(float(candles[k]["close"]) for k in range(i1, i2 + 1))
    current_close = float(candles[-1]["close"])
    breakdown = current_close < neckline

    if high_not_broken and volume_shrink and breakdown:
        return {
            "type": "m_top",
            "signal": "sell",
            "desc": f"📉 M头跌破：顶1={high1:.3f} 顶2={high2:.3f}，颈线={neckline:.3f}，当前={current_close:.3f}，缩量确认",
            "neckline": neckline,
        }
    return {}


def detect_cci_signals(cci_values: list) -> dict:
    """
    检测 CCI 超买/超卖穿越信号

    买入信号：CCI 从 <-100 向上穿越 -100
    卖出信号：CCI 从 >+100 向下穿越 +100
    """
    # 过滤掉 None 值
    valid = [(i, v) for i, v in enumerate(cci_values) if v is not None]
    if len(valid) < 2:
        return {}

    prev_val = valid[-2][1]
    curr_val = valid[-1][1]

    if prev_val < -100 and curr_val >= -100:
        return {
            "type": "cci_oversold_cross",
            "signal": "buy",
            "desc": f"📡 CCI 超卖回穿：{prev_val:.1f} → {curr_val:.1f}，超跌反弹确认",
            "value": curr_val,
        }
    if prev_val > 100 and curr_val <= 100:
        return {
            "type": "cci_overbought_cross",
            "signal": "sell",
            "desc": f"📡 CCI 超买回穿：{prev_val:.1f} → {curr_val:.1f}，冲高见顶确认",
            "value": curr_val,
        }

    # 极值预警（未穿越但已进入区间）
    if curr_val <= -120:
        return {
            "type": "cci_deep_oversold",
            "signal": "watch_buy",
            "desc": f"⚠️ CCI 深度超卖 {curr_val:.1f}（等待向上穿越 -100 买入）",
            "value": curr_val,
        }
    if curr_val >= 120:
        return {
            "type": "cci_deep_overbought",
            "signal": "watch_sell",
            "desc": f"⚠️ CCI 深度超买 {curr_val:.1f}（等待向下穿越 +100 卖出）",
            "value": curr_val,
        }

    return {}


def detect_macd_signals(hist: list, dif: list, dea: list) -> dict:
    """
    检测 MACD 金叉/死叉及绿柱/红柱萎缩信号
    """
    if len(hist) < 3:
        return {}

    # 金叉（DIF 上穿 DEA）
    if dif[-2] < dea[-2] and dif[-1] >= dea[-1]:
        return {
            "type": "macd_golden_cross",
            "signal": "buy",
            "desc": f"🟡 MACD 5分钟金叉：DIF={dif[-1]:.4f} 上穿 DEA={dea[-1]:.4f}，动能翻多",
        }
    # 死叉（DIF 下穿 DEA）
    if dif[-2] > dea[-2] and dif[-1] <= dea[-1]:
        return {
            "type": "macd_death_cross",
            "signal": "sell",
            "desc": f"⚫ MACD 5分钟死叉：DIF={dif[-1]:.4f} 下穿 DEA={dea[-1]:.4f}，动能翻空",
        }
    # 绿柱萎缩（空头收缩，可能反弹）
    if hist[-3] < 0 and hist[-2] < 0 and hist[-1] < 0:
        if abs(hist[-1]) < abs(hist[-2]) and abs(hist[-2]) < abs(hist[-3]):
            return {
                "type": "macd_histogram_shrinking_bear",
                "signal": "watch_buy",
                "desc": f"🔻 MACD 绿柱连续萎缩 ({hist[-3]:.4f}→{hist[-2]:.4f}→{hist[-1]:.4f})，空头力竭，关注底部反转",
            }
    # 红柱萎缩（多头收缩，可能回落）
    if hist[-3] > 0 and hist[-2] > 0 and hist[-1] > 0:
        if abs(hist[-1]) < abs(hist[-2]) and abs(hist[-2]) < abs(hist[-3]):
            return {
                "type": "macd_histogram_shrinking_bull",
                "signal": "watch_sell",
                "desc": f"🔺 MACD 红柱连续萎缩 ({hist[-3]:.4f}→{hist[-2]:.4f}→{hist[-1]:.4f})，多头力竭，关注顶部回落",
            }
    return {}


def detect_volume_signals(candles: list, lookback: int = 5) -> dict:
    """
    检测量价背离或放量突破信号

    买入：缩量砸盘后放量拉升
    卖出：放量冲高后缩量（量价背离）
    """
    if len(candles) < lookback + 2:
        return {}

    recent = candles[-(lookback + 2):]
    vols = [float(c["volume"]) for c in recent]
    closes = [float(c["close"]) for c in recent]
    avg_vol = sum(vols[:-2]) / len(vols[:-2])

    prev_vol = vols[-2]
    curr_vol = vols[-1]
    prev_close = closes[-2]
    curr_close = closes[-1]

    # 放量拉升（放量突破）
    if curr_close > prev_close and curr_vol > avg_vol * 1.5:
        return {
            "type": "volume_breakout",
            "signal": "buy",
            "desc": f"🚀 放量拉升：当前量 {curr_vol:.0f} vs 均量 {avg_vol:.0f}（+{(curr_vol/avg_vol-1)*100:.0f}%），价格同步上涨",
        }
    # 量价背离（价涨量缩）
    if curr_close > prev_close and curr_vol < prev_vol * 0.6:
        return {
            "type": "volume_price_divergence",
            "signal": "watch_sell",
            "desc": f"⚡ 量价背离：价格上涨但成交量萎缩（当前量 {curr_vol:.0f} < 前量 {prev_vol:.0f} 的 60%），可能虚假上涨",
        }
    # 放量砸盘（恐慌抛盘）
    if curr_close < prev_close and curr_vol > avg_vol * 2.0:
        return {
            "type": "volume_panic_sell",
            "signal": "watch_buy",
            "desc": f"🩸 放量恐慌砸盘：量 {curr_vol:.0f} vs 均量 {avg_vol:.0f}（+{(curr_vol/avg_vol-1)*100:.0f}%），可能是阶段性底部",
        }
    return {}


def detect_vwap_signals(current: float, vwap: float) -> dict:
    """
    检测当前价格相对分时均价（VWAP）的偏离信号
    """
    if vwap <= 0 or current <= 0:
        return {}
    deviation = calc_vwap_deviation(current, vwap)
    if deviation >= 3.0:
        return {
            "type": "vwap_overbought",
            "signal": "watch_sell",
            "desc": f"📊 VWAP 超买：现价 {current:.3f} 高于均价 {vwap:.3f} 偏离 +{deviation:.1f}%（≥+3%），关注高抛点",
        }
    if deviation <= -3.0:
        return {
            "type": "vwap_oversold",
            "signal": "watch_buy",
            "desc": f"📊 VWAP 超卖：现价 {current:.3f} 低于均价 {vwap:.3f} 偏离 {deviation:.1f}%（≤-3%），关注低吸点",
        }
    return {}


# ──────────────────────────── 主扫描引擎 ────────────────────────────

SIGNAL_PRIORITY = {
    # 强信号（穿越型）权重 3：CCI 穿越、MACD 金叉/死叉、W底/M头形态
    "buy": 3,
    "sell": 3,
    # 观察信号（预警型）权重 2：CCI 深度超卖/超买、MACD 柱萎缩、VWAP 偏离、放量砸盘
    "watch_buy": 2,
    "watch_sell": 2,
}

SIGNAL_EMOJIS = {
    "buy": "🟢 买入信号",
    "sell": "🔴 卖出信号",
    "watch_buy": "🟡 关注低吸",
    "watch_sell": "🟠 关注高抛",
}


def scan_symbol(symbol: str, market: str = "AUTO", verbose: bool = False) -> dict:
    """
    对单只股票执行全维度信号扫描

    Returns:
        包含信号列表和综合评分的结果字典
    """
    print(f"\n  📡 正在扫描 {symbol} ({market})...", flush=True)

    # 1. 拉取 15分钟 K 线（定趋势）
    k15 = fetch_minute_kline(symbol, market, scale=15, datalen=20)
    # 2. 拉取 5分钟 K 线（核心战术板）
    k5 = fetch_minute_kline(symbol, market, scale=5, datalen=60)
    # 3. 拉取实时报价（VWAP）
    rt = fetch_realtime_quote(symbol, market)

    if not k5:
        return {"symbol": symbol, "market": market, "error": "无法获取 5 分钟 K 线数据"}

    # 提取数值序列
    closes5 = [float(c["close"]) for c in k5]
    highs5 = [float(c["high"]) for c in k5]
    lows5 = [float(c["low"]) for c in k5]

    # 计算指标
    cci_vals = calc_cci(highs5, lows5, closes5, period=14)
    dif, dea, hist = calc_macd(closes5)

    # 信号汇集
    signals = []

    # (A) K 线形态信号
    h = detect_hammer(k5)
    if h:
        signals.append(h)

    ss = detect_shooting_star(k5)
    if ss:
        signals.append(ss)

    wb = detect_w_bottom(k5)
    if wb:
        signals.append(wb)

    mt = detect_m_top(k5)
    if mt:
        signals.append(mt)

    # (B) CCI 信号
    cci_sig = detect_cci_signals(cci_vals)
    if cci_sig:
        signals.append(cci_sig)

    # (C) MACD 信号
    macd_sig = detect_macd_signals(hist, dif, dea)
    if macd_sig:
        signals.append(macd_sig)

    # (D) 成交量信号
    vol_sig = detect_volume_signals(k5)
    if vol_sig:
        signals.append(vol_sig)

    # (E) VWAP 偏离信号
    if rt and rt.get("vwap", 0) > 0 and rt.get("current", 0) > 0:
        vwap_sig = detect_vwap_signals(rt["current"], rt["vwap"])
        if vwap_sig:
            signals.append(vwap_sig)

    # 综合评分（买/卖信号优先级加权）
    # 去重：同一类型的信号只计算一次（避免 watch_* 和 strong 信号双重计分）
    seen_types = set()
    deduped_signals = []
    for s in signals:
        if s["type"] not in seen_types:
            seen_types.add(s["type"])
            deduped_signals.append(s)
    signals = deduped_signals

    buy_score = sum(SIGNAL_PRIORITY.get(s["signal"], 1) for s in signals if "buy" in s["signal"])
    sell_score = sum(SIGNAL_PRIORITY.get(s["signal"], 1) for s in signals if "sell" in s["signal"])

    # 15分钟趋势判断
    trend_15m = "震荡"
    if k15 and len(k15) >= 5:
        c15 = [float(c["close"]) for c in k15]
        if c15[-1] > c15[-5]:
            trend_15m = "📈 上行"
        elif c15[-1] < c15[-5]:
            trend_15m = "📉 下行"

    return {
        "symbol": symbol,
        "market": market,
        "name": rt.get("name", symbol),
        "current": rt.get("current", closes5[-1] if closes5 else 0),
        "prev_close": rt.get("prev_close", 0),
        "vwap": rt.get("vwap", 0),
        "trend_15m": trend_15m,
        "latest_cci": round(cci_vals[-1], 2) if cci_vals and cci_vals[-1] is not None else None,
        "latest_macd_hist": round(hist[-1], 4) if hist else None,
        "signals": signals,
        "buy_score": buy_score,
        "sell_score": sell_score,
        "signal_count": len(signals),
    }


def format_result(result: dict, cost: float = None) -> str:
    """格式化单只股票的扫描结果为可读文本"""
    if "error" in result:
        return f"  ❌ {result['symbol']}: {result['error']}"

    lines = []
    sym = result["symbol"]
    name = result["name"]
    curr = result["current"]
    prev = result["prev_close"]
    vwap = result["vwap"]
    pct = (curr - prev) / prev * 100 if prev > 0 else 0
    pct_str = f"+{pct:.2f}%" if pct >= 0 else f"{pct:.2f}%"

    title = f"  ┌─ {name} ({sym}) │ 现价: {curr:.3f} {pct_str}"
    if cost is not None:
        cost_pct = (curr - cost) / abs(cost) * 100 if cost != 0 else 0
        cost_str = f"+{cost_pct:.2f}%" if cost_pct >= 0 else f"{cost_pct:.2f}%"
        title += f" │ 成本: {cost:.3f} ({cost_str})"
    lines.append(title)

    lines.append(f"  │  VWAP: {vwap:.3f}  │  15分趋势: {result['trend_15m']}  │  CCI(5m): {result['latest_cci']}  │  MACD柱(5m): {result['latest_macd_hist']}")

    sigs = result["signals"]
    if not sigs:
        lines.append("  │  📭 暂无明显信号，继续持仓观察")
    else:
        # 精确分类：强信号（buy/sell）和关注信号（watch_buy/watch_sell）分开展示
        strong_buy = [s for s in sigs if s["signal"] == "buy"]
        strong_sell = [s for s in sigs if s["signal"] == "sell"]
        watch_buy_sigs = [s for s in sigs if s["signal"] == "watch_buy"]
        watch_sell_sigs = [s for s in sigs if s["signal"] == "watch_sell"]

        for s in strong_buy:
            lines.append(f"  │  {SIGNAL_EMOJIS['buy']}: {s['desc']}")
        for s in strong_sell:
            lines.append(f"  │  {SIGNAL_EMOJIS['sell']}: {s['desc']}")
        for s in watch_buy_sigs:
            lines.append(f"  │  {SIGNAL_EMOJIS['watch_buy']}: {s['desc']}")
        for s in watch_sell_sigs:
            lines.append(f"  │  {SIGNAL_EMOJIS['watch_sell']}: {s['desc']}")

        # 综合建议
        b, sl = result["buy_score"], result["sell_score"]
        if b >= 4:
            advice = "🟢 多信号共振看多，可考虑做 T 低吸"
        elif sl >= 4:
            advice = "🔴 多信号共振看空，可考虑做 T 高抛"
        elif b > sl:
            advice = "🟡 偏向看多，轻仓关注低吸机会"
        elif sl > b:
            advice = "🟠 偏向看空，注意控仓防止追高"
        else:
            advice = "⚪ 信号中性，暂观望等待明确方向"
        lines.append(f"  │  💡 综合建议: {advice}（多空分: {b}/{sl}）")

    lines.append("  └" + "─" * 60)
    return "\n".join(lines)


def is_trading_session() -> bool:
    """判断当前是否在 A 股交易时段（09:30-11:30 或 13:00-15:00）"""
    now = datetime.now(ZoneInfo("Asia/Shanghai")).time()
    am = dtime(9, 30) <= now <= dtime(11, 30)
    pm = dtime(13, 0) <= now <= dtime(15, 0)
    return am or pm


# ──────────────────────────── CLI 入口 ────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="盘中 T+0 信号扫描器 —— 基于 5 分钟 K 线 CCI/MACD/量价形态",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 扫描贵州茅台和宁德时代（单次）
  uv run python scanner.py --symbols 600519,300750

  # 每 5 分钟自动循环扫描，持续 2 小时
  uv run python scanner.py --symbols 600519,300750 --interval 300 --duration 120

  # 从持仓文件中读取所有 A 股标的进行扫描
  uv run python scanner.py --portfolio /path/to/portfolio.json --market CN

  # 带成本价的精准报告（需指定对应成本）
  uv run python scanner.py --symbols 600519,300750 --costs 1500.00,200.00
"""
    )
    parser.add_argument(
        "--symbols", "-s",
        help="股票代码，多个用逗号分隔（如：600519,300750,601318）"
    )
    parser.add_argument(
        "--market", "-m",
        default="CN",
        help="市场类型：CN/HK/AUTO（默认：CN）"
    )
    parser.add_argument(
        "--costs", "-c",
        help="对应的成本价，顺序与 --symbols 一致，逗号分隔（如：1500.00,200.00）"
    )
    parser.add_argument(
        "--portfolio", "-p",
        help="从 portfolio.json 持仓文件中自动读取所有指定市场的持仓"
    )
    parser.add_argument(
        "--interval", "-i",
        type=int,
        default=0,
        help="循环扫描间隔（秒），0 表示只扫描一次（默认：0）"
    )
    parser.add_argument(
        "--duration", "-d",
        type=int,
        default=60,
        help="循环扫描总时长（分钟），超时后自动结束（默认：60）"
    )
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="强制扫描（即使当前非交易时段）"
    )
    parser.add_argument(
        "--json-only", "-j",
        action="store_true",
        help="只输出 JSON 格式数据，便于下游程序消费"
    )

    args = parser.parse_args()

    # ── 组装扫描标的列表
    targets = []  # [{symbol, market, cost}]

    if args.portfolio:
        try:
            with open(os.path.expanduser(args.portfolio), "r", encoding="utf-8") as f:
                port = json.load(f)
            holdings = port.get("holdings", port) if isinstance(port, dict) else port
            for h in holdings:
                mkt = h.get("market", "CN").upper()
                if args.market.upper() != "ALL" and mkt != args.market.upper():
                    continue
                if mkt in ("FUND",):
                    continue
                targets.append({
                    "symbol": h.get("证券代码") or h.get("symbol"),
                    "market": mkt,
                    "cost": float(h.get("成本价", h.get("cost", 0))),
                    "name": h.get("证券名称", ""),
                })
        except Exception as e:
            print(f"❌ 读取持仓文件失败: {e}")
            sys.exit(1)

    elif args.symbols:
        syms = [s.strip() for s in args.symbols.split(",") if s.strip()]
        costs_raw = [c.strip() for c in args.costs.split(",")] if args.costs else []
        for i, sym in enumerate(syms):
            cost = float(costs_raw[i]) if i < len(costs_raw) else None
            targets.append({"symbol": sym, "market": args.market, "cost": cost})

    else:
        parser.print_help()
        sys.exit(0)

    if not targets:
        print("⚠️ 没有找到任何扫描标的，请检查 --symbols 或 --portfolio 参数。")
        sys.exit(0)

    # ── 循环扫描主循环
    start_ts = time.time()
    max_duration_sec = args.duration * 60
    round_num = 0

    while True:
        round_num += 1
        now_str = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M:%S")

        if not args.force and not is_trading_session():
            print(f"\n⏰ [{now_str}] 当前非 A 股交易时段（09:30-11:30 / 13:00-15:00），跳过扫描。")
            print("   如需强制扫描，请添加 --force 参数。")
            if args.interval <= 0:
                break
        else:
            print(f"\n{'='*70}")
            print(f"🔍 第 {round_num} 轮盘中 T+0 信号扫描 [{now_str}]")
            print(f"{'='*70}")

            all_results = []
            for t in targets:
                result = scan_symbol(t["symbol"], t["market"])
                if t.get("cost"):
                    result["cost"] = t["cost"]
                all_results.append(result)

            if args.json_only:
                print(json.dumps(all_results, ensure_ascii=False, indent=2))
            else:
                # 按信号强度降序排列
                all_results.sort(key=lambda x: x.get("buy_score", 0) + x.get("sell_score", 0), reverse=True)
                for r in all_results:
                    print(format_result(r, cost=r.get("cost")))

                # 汇总
                actionable = [r for r in all_results if r.get("signal_count", 0) > 0]
                print(f"\n📊 本轮汇总: 扫描 {len(all_results)} 只，{len(actionable)} 只有信号")

        if args.interval <= 0:
            break

        elapsed = time.time() - start_ts
        if elapsed >= max_duration_sec:
            print(f"\n⏹ 已达到最大扫描时长 {args.duration} 分钟，自动结束。")
            break

        remaining = max_duration_sec - elapsed
        next_wait = min(args.interval, remaining)
        print(f"\n⏳ {args.interval}s 后进行下一轮扫描（剩余时长: {int(remaining/60)}分{int(remaining%60)}秒）...")
        time.sleep(next_wait)

    print("\n✅ 扫描完成。")


if __name__ == "__main__":
    main()
