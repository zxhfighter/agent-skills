#!/usr/bin/env python3

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import sys

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

from invest_core.data_utils.symbol import infer_market
from invest_core.indicator_pipeline import fetch_indicator_dataframe
from templates.base import ensure_indicator_columns
from templates.momentum_templates import (
    detect_macd_bearish_divergence,
    detect_macd_bullish_divergence,
    detect_oversold_rebound,
)
from templates.pattern_templates import (
    detect_bullish_engulfing_reversal,
    detect_double_bottom,
    detect_double_top,
    detect_hammer_reversal,
    detect_platform_breakout,
)
from templates.registry import DETECTORS, TEMPLATE_ORDER, STRATEGY_REGISTRY
STRATEGY_WEIGHTS = {item["name"]: item.get("weight", 5) for item in STRATEGY_REGISTRY}
from templates.trend_templates import (
    detect_520_strategy,
    detect_low_volume_new_high,
    detect_low_volume_pullback,
    detect_ma20_below_reversal,
)
from templates.volume_price_templates import (
    detect_bottom_rebound_with_volume,
    detect_low_volume_behavior,
    detect_secondary_volume_breakout,
    detect_support_breakdown,
    detect_unusual_turnover,
    detect_volume_breakout,
    detect_volume_price_divergence,
    detect_volume_stagnation,
)

ALLOWED_MARKETS = {"AUTO", "CN", "HK", "US"}
ALLOWED_PERIODS = {"day", "week", "month"}
DEFAULT_LIMIT = 120

__all__ = [
    "TEMPLATE_ORDER",
    "ensure_indicator_columns",
    "detect_520_strategy",
    "detect_double_bottom",
    "detect_double_top",
    "detect_macd_bullish_divergence",
    "detect_macd_bearish_divergence",
    "detect_volume_breakout",
    "detect_bottom_rebound_with_volume",
    "detect_unusual_turnover",
    "detect_volume_price_divergence",
    "detect_volume_stagnation",
    "detect_low_volume_pullback",
    "detect_platform_breakout",
    "detect_low_volume_new_high",
    "detect_hammer_reversal",
    "detect_support_breakdown",
    "detect_bullish_engulfing_reversal",
    "detect_oversold_rebound",
    "detect_ma20_below_reversal",
    "detect_low_volume_behavior",
    "detect_secondary_volume_breakout",
    "analyze_dataframe",
    "analyze_portfolio",
    "fetch_strategy_report",
    "main",
]


def _build_summary(df: pd.DataFrame, matches: list[dict]) -> dict:
    latest = df.iloc[-1]
    current = float(latest["Close"])
    atr = float(latest["ATR"])
    buy_count = sum(1 for item in matches if item["bias"] == "buy")
    sell_count = sum(1 for item in matches if item["bias"] == "sell")

    # 依据注册表策略权重，进行多因素加权打分决策判定
    buy_score = sum(STRATEGY_WEIGHTS.get(item["template"], 5) for item in matches if item["bias"] == "buy")
    sell_score = sum(STRATEGY_WEIGHTS.get(item["template"], 5) for item in matches if item["bias"] == "sell")

    if buy_score > sell_score and buy_score >= 3:
        decision = "buy"
    elif sell_score > buy_score and sell_score >= 3:
        decision = "sell"
    elif buy_score == sell_score == 0:
        decision = "hold"
    else:
        decision = "watch"

    # 优先从命中决策方向的匹配策略中提取专属交易区间
    custom_entry = None
    custom_stop_loss = None
    custom_target = None

    decision_matches = [m for m in matches if m["bias"] == decision]
    if decision_matches:
        for m in decision_matches:
            evidence = m.get("evidence", {})
            if "entry_range" in evidence:
                custom_entry = evidence["entry_range"]
            if "stop_loss_range" in evidence:
                custom_stop_loss = evidence["stop_loss_range"]
            if "target_range" in evidence:
                custom_target = evidence["target_range"]
            if custom_entry or custom_stop_loss or custom_target:
                break  # 找到首个提供特定交易区间的匹配策略即可

    # 根据最终决策来计算 entry_range, stop_loss_range, target_range
    if decision == "buy":
        entry_range = custom_entry or [round(current - 0.5 * atr, 4), round(current + 0.3 * atr, 4)]
        stop_loss_range = custom_stop_loss or [round(current - 1.8 * atr, 4), round(current - 1.2 * atr, 4)]
        target_range = custom_target or [round(current + 2.0 * atr, 4), round(current + 3.0 * atr, 4)]
    elif decision == "sell":
        # 做空或卖出的止损价在上方，盈利目标价在下方
        entry_range = custom_entry or [round(current - 0.3 * atr, 4), round(current + 0.5 * atr, 4)]
        stop_loss_range = custom_stop_loss or [round(current + 1.2 * atr, 4), round(current + 1.8 * atr, 4)]
        target_range = custom_target or [round(current - 3.0 * atr, 4), round(current - 2.0 * atr, 4)]
    else:
        # hold 或 watch 决策时使用默认多头偏向区间作为中立参考
        entry_range = [round(current - 0.5 * atr, 4), round(current + 0.3 * atr, 4)]
        stop_loss_range = [round(current - 1.8 * atr, 4), round(current - 1.2 * atr, 4)]
        target_range = [round(current + 2.0 * atr, 4), round(current + 3.0 * atr, 4)]

    # 动态、真实地计算盈亏比：
    # risk_reward = |目标价中点 - 入场价中点| / |入场价中点 - 止损价中点|
    entry_mid = sum(entry_range) / 2.0
    stop_loss_mid = sum(stop_loss_range) / 2.0
    target_mid = sum(target_range) / 2.0
    
    risk = abs(entry_mid - stop_loss_mid)
    reward = abs(target_mid - entry_mid)
    risk_reward = round(reward / max(risk, 0.001), 2)

    summary = {
        "decision": decision,
        "matched_count": len(matches),
        "bias_count": {"buy": buy_count, "sell": sell_count},
        "weighted_scores": {"buy": buy_score, "sell": sell_score},
        "entry_range": entry_range,
        "stop_loss_range": stop_loss_range,
        "target_range": target_range,
        "risk_reward": risk_reward,
    }
    return summary


def analyze_dataframe(df: pd.DataFrame, symbol: str, market: str = "CN") -> dict:
    enriched = ensure_indicator_columns(df)
    matches = [result for result in (detector(enriched) for detector in DETECTORS) if result["matched"]]
    summary = _build_summary(enriched, matches)
    return {
        "meta": {
            "symbol": symbol,
            "market": market,
            "records": len(enriched),
            "templates": TEMPLATE_ORDER,
        },
        "summary": summary,
        "matches": matches,
    }


def check_week_trend(symbol: str, market: str) -> str:
    """
    检查周 K 线大趋势。
    返回 "up"（周线 MA5 > MA20，且 Close > MA20，代表强多头大势）
    返回 "down"（周线 MA5 < MA20，且 Close < MA20，代表空头深渊大势）
    返回 "sideways"（震荡或无趋势）
    """
    try:
        df_week = fetch_indicator_dataframe(
            symbol,
            market=market,
            period="week",
            limit=30,
            indicators=["ma"],
            indicator_params={"ma": {"periods": (5, 20), "calc_type": "MA"}},
        )
        if df_week is None or len(df_week) < 20:
            return "sideways"
        
        latest = df_week.iloc[-1]
        ma5 = float(latest["MA5"])
        ma20 = float(latest["MA20"])
        close = float(latest["Close"])
        
        if ma5 > ma20 and close > ma20:
            return "up"
        elif ma5 < ma20 and close < ma20:
            return "down"
    except Exception:
        pass
    return "sideways"


def fetch_strategy_report(symbol: str, market: str = "AUTO", period: str = "day", limit: int = DEFAULT_LIMIT, enable_mtf: bool = True) -> dict | None:
    resolved_market = infer_market(symbol) if market == "AUTO" else market
    df = fetch_indicator_dataframe(
        symbol,
        market=resolved_market,
        period=period,
        limit=limit,
        indicators=["ma", "macd", "atr", "rsi", "kdj"],
        indicator_params={"ma": {"periods": (5, 20), "calc_type": "MA"}},
    )
    if df is None or df.empty:
        return None
    
    report = analyze_dataframe(df, symbol=symbol, market=resolved_market)
    
    # 只有当主分析周期为日线时才做周线 MTF 共振过滤
    if period == "day" and enable_mtf:
        week_trend = check_week_trend(symbol, resolved_market)
        report["meta"]["week_trend"] = week_trend
        
        decision = report["summary"]["decision"]
        
        if decision == "buy":
            if week_trend == "down":
                report["summary"]["mtf_resonance"] = "warn_counter_trend"
                report["summary"]["mtf_message"] = "警告：周线大周期处于空头大势，日线买入属逆势交易，建议轻仓或观望。"
            elif week_trend == "up":
                report["summary"]["mtf_resonance"] = "confirmed_bullish"
                report["summary"]["mtf_message"] = "共振：日线买入信号与周线多头大势共振，多头力量强劲，信号可信度极高。"
            else:
                report["summary"]["mtf_resonance"] = "neutral"
                report["summary"]["mtf_message"] = "日线买入信号，周线大趋势处于震荡状态。"
        elif decision == "sell":
            if week_trend == "up":
                report["summary"]["mtf_resonance"] = "warn_counter_trend"
                report["summary"]["mtf_message"] = "警告：周线大周期处于多头排列，日线卖出（做空）属逆大势交易，需防空头陷阱。"
            elif week_trend == "down":
                report["summary"]["mtf_resonance"] = "confirmed_bearish"
                report["summary"]["mtf_message"] = "共振：日线卖出信号与周线空头大势共振，跌势确立，建议规避。"
            else:
                report["summary"]["mtf_resonance"] = "neutral"
                report["summary"]["mtf_message"] = "日线卖出信号，周线大趋势处于震荡状态。"
        else:
            report["summary"]["mtf_resonance"] = "neutral"
            report["summary"]["mtf_message"] = "日线无多空单边策略信号。"
    else:
        report["meta"]["week_trend"] = "disabled"
        report["summary"]["mtf_resonance"] = "disabled"
        report["summary"]["mtf_message"] = ""
        
    return report


def load_portfolio_holdings(path: str, market: str = "AUTO") -> list[dict]:
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)

    holdings = payload.get("holdings", []) if isinstance(payload, dict) else []
    if market == "AUTO":
        return holdings
    return [item for item in holdings if item.get("market") == market]


def analyze_portfolio(portfolio_path: str, market: str = "AUTO", period: str = "day", limit: int = DEFAULT_LIMIT, max_workers: int = 4) -> dict:
    holdings = load_portfolio_holdings(portfolio_path, market=market)
    results: list[dict] = []
    decision_count = {"buy": 0, "hold": 0, "sell": 0, "watch": 0}
    no_data = 0

    def worker(holding: dict) -> dict:
        symbol = holding.get("证券代码") or holding.get("symbol")
        name = holding.get("证券名称") or holding.get("name") or symbol
        item_market = holding.get("market", market if market != "AUTO" else "AUTO")
        try:
            report = fetch_strategy_report(symbol, market=item_market, period=period, limit=limit)
        except Exception:
            report = None
        return {
            "symbol": symbol,
            "name": name,
            "market": item_market,
            "report": report
        }

    # 使用线程池并发获取报告，限制 max_workers 以平滑流量，防止突发请求导致被腾讯 API 限流
    temp_results = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(worker, holding) for holding in holdings]
        for future in as_completed(futures):
            temp_results.append(future.result())

    # 按照原 holdings 里的股票顺序，对并发分析后的结果进行顺序排列，保证最终输出顺序一致
    symbol_to_res = {res["symbol"]: res for res in temp_results}
    
    for holding in holdings:
        symbol = holding.get("证券代码") or holding.get("symbol")
        res = symbol_to_res.get(symbol)
        if not res:
            continue

        item_market = res["market"]
        report = res["report"]
        if report is None:
            no_data += 1
            results.append(
                {
                    "symbol": symbol,
                    "name": res["name"],
                    "market": item_market,
                    "decision": "no_data",
                    "matched_count": 0,
                    "matched_templates": [],
                }
            )
            continue

        decision = report["summary"]["decision"]
        decision_count[decision] = decision_count.get(decision, 0) + 1
        results.append(
            {
                "symbol": symbol,
                "name": res["name"],
                "market": item_market,
                "decision": decision,
                "matched_count": report["summary"]["matched_count"],
                "matched_templates": [item["template"] for item in report["matches"]],
                "report": report,
            }
        )

    analyzed = len(results)
    return {
        "meta": {
            "portfolio_path": portfolio_path,
            "market_filter": market,
            "period": period,
            "limit": limit,
            "max_workers": max_workers,
        },
        "summary": {
            "total": len(holdings),
            "analyzed": analyzed,
            "no_data": no_data,
            "decision_count": decision_count,
        },
        "results": results,
    }


def load_input_dataframe(path: str) -> pd.DataFrame:
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if isinstance(payload, dict) and "data" in payload:
        payload = payload["data"]
    return pd.DataFrame(payload)


def render_text_report(report: dict) -> None:
    meta = report["meta"]
    summary = report["summary"]
    print(f"Technical strategy report for {meta['market']}:{meta['symbol']}")
    print(f"- decision: {summary['decision']}")
    print(f"- matched_count: {summary['matched_count']}")
    print(f"- entry_range: {summary['entry_range']}")
    print(f"- stop_loss_range: {summary['stop_loss_range']}")
    print(f"- target_range: {summary['target_range']}")
    for match in report["matches"]:
        print(f"- {match['template']}: {match['reason']}")


def render_portfolio_text_report(report: dict) -> None:
    meta = report["meta"]
    summary = report["summary"]
    print(f"Portfolio strategy table: market={meta['market_filter']} period={meta['period']} total={summary['total']}")
    for item in report["results"]:
        print(
            f"- {item['market']}:{item['symbol']} {item['name']} "
            f"decision={item['decision']} matched={item['matched_count']} "
            f"templates={','.join(item['matched_templates']) if item['matched_templates'] else '-'}"
        )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate rule-based technical strategy decisions for a stock.")
    parser.add_argument("--symbol", help="Stock symbol such as 600519 or NVDA.")
    parser.add_argument("--portfolio", help="Portfolio JSON path for batch strategy scanning.")
    parser.add_argument("--market", default="AUTO", help="Market type: AUTO/CN/HK/US.")
    parser.add_argument("--period", default="day", help="K-line period: day/week/month.")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="Number of rows to analyze.")
    parser.add_argument("--input-json", help="Offline input file for tests or deterministic evaluation.")
    parser.add_argument("--json-only", action="store_true", help="Print JSON only.")
    args = parser.parse_args(argv)

    if not args.symbol and not args.input_json and not args.portfolio:
        parser.error("Either --symbol, --portfolio or --input-json is required.")
    if args.market not in ALLOWED_MARKETS:
        parser.error(f"--market must be one of {sorted(ALLOWED_MARKETS)}")
    if args.period not in ALLOWED_PERIODS:
        parser.error(f"--period must be one of {sorted(ALLOWED_PERIODS)}")
    if args.limit <= 0:
        parser.error("--limit must be greater than 0")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.portfolio:
        report = analyze_portfolio(args.portfolio, market=args.market, period=args.period, limit=args.limit)
    elif args.input_json:
        symbol = args.symbol or "FIXTURE"
        market = args.market if args.market != "AUTO" else "CN"
        report = analyze_dataframe(load_input_dataframe(args.input_json), symbol=symbol, market=market)
    else:
        report = fetch_strategy_report(args.symbol, market=args.market, period=args.period, limit=args.limit)
        if report is None:
            print("未获取到有效的策略分析数据。")
            return 1

    if args.json_only:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        if args.portfolio:
            render_portfolio_text_report(report)
        else:
            render_text_report(report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
