#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import contextlib
import io
import json
import math
import os
import sys
import time

import pandas as pd
import requests

from invest_core.indicator_pipeline import fetch_indicator_dataframe
from invest_core.market_sentiment import colorful_print, fetch_market_indices
from invest_core.portfolio_ledger import build_ledger_data, build_ledger_data_from_portfolio, load_portfolio, normalize_portfolio
from invest_core.sector_service import fetch_top_sectors as fetch_top_sectors_from_core


class Colors:
    RED, GREEN, CYAN, WHITE, YELLOW, GREY, BOLD, ENDC = '\033[91m', '\033[92m', '\033[96m', '\033[97m', '\033[93m', '\033[90m', '\033[1m', '\033[0m'


VERSION = "v5.0.0"
RETRY_DELAYS = [0.0, 0.5, 1.0, 2.0]
TECH_REVIEW_LIMIT = 250
TECH_SIGNAL_TOP_N = 5
TECH_INDICATOR_PARAMS = {
    "ma": {"periods": (5, 20, 60, 120, 250), "calc_type": "MA"},
}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="生成盘后深度复盘报告",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=(
            "示例:\n"
            "  uv run python skills/stock-daily-review/scripts/daily_review.py\n"
            "  uv run python skills/stock-daily-review/scripts/daily_review.py --tech-top-n 5\n"
            "  uv run python skills/stock-daily-review/scripts/daily_review.py -f ~/.local/share/agent-skills/invest/portfolio.json -v"
        ),
    )
    parser.add_argument("-p", "--portfolio", help="持仓 JSON 字符串，或持仓 JSON 文件路径")
    parser.add_argument("-f", "--file", help="指定持仓 JSON 文件路径")
    parser.add_argument("-v", "--verbose", action="store_true", help="显示详细调试日志")
    parser.add_argument("--tech-top-n", type=int, default=TECH_SIGNAL_TOP_N, help=f"技术面异动最多展示前 N 个持仓，默认 {TECH_SIGNAL_TOP_N}")
    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument("--json-only", action="store_true", help="只输出标准 JSON")
    output_group.add_argument("--terminal-only", action="store_true", help="只输出终端复盘报告")
    return parser.parse_args(argv)


def debug(message, verbose):
    if verbose:
        print(f"{Colors.GREY}[DEBUG] {message}{Colors.ENDC}")


def request_json(url, timeout=5):
    last_error = None
    for delay in RETRY_DELAYS:
        if delay:
            time.sleep(delay)
        try:
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f"{url} 请求失败: {last_error}")


def fetch_market_sentiment():
    url = "http://web.ifzq.gtimg.cn/appstock/app/home/shsz_change?param=shsz_change"
    resp = request_json(url, timeout=5)
    if not resp or "data" not in resp or not resp["data"] or not isinstance(resp["data"], dict):
        raise ValueError("腾讯财经全场情绪接口返回空数据")
    data = resp["data"].get("shsz_change")
    if not data:
        raise ValueError("腾讯财经全场情绪接口缺少 shsz_change 字段")
    return {
        "up": data["up"],
        "down": data["down"],
        "flat": data["flat"],
        "amount": float(data["amount"]) / 10000.0,
    }


def fetch_top_sectors():
    return fetch_top_sectors_from_core(limit=3)


def get_default_portfolio_path():
    invest_dir = os.path.expanduser(os.environ.get("INVEST_DATA_DIR", "~/.local/share/agent-skills/invest"))
    return os.path.join(invest_dir, "portfolio.json")


def resolve_portfolio_source(portfolio_input=None, file_path=None):
    if portfolio_input:
        candidate_path = os.path.expanduser(portfolio_input)
        if os.path.exists(candidate_path):
            return candidate_path, None, candidate_path
        try:
            return None, json.loads(portfolio_input), "CLI JSON 字符串"
        except json.JSONDecodeError as exc:
            raise ValueError("--portfolio 必须是 JSON 字符串或现有文件路径") from exc

    if file_path:
        candidate_path = os.path.expanduser(file_path)
        if not os.path.exists(candidate_path):
            raise FileNotFoundError(f"未找到持仓文件: {candidate_path}")
        return candidate_path, None, candidate_path

    candidate_path = get_default_portfolio_path()
    if not os.path.exists(candidate_path):
        raise FileNotFoundError(f"未找到默认持仓文件: {candidate_path}")
    return candidate_path, None, candidate_path


def fetch_portfolio_data(portfolio_input=None, file_path=None):
    portfolio_path, portfolio_data, source_label = resolve_portfolio_source(portfolio_input, file_path)
    normalized_holdings = normalize_portfolio(load_portfolio(portfolio_path) if portfolio_path else portfolio_data)
    output_data = (
        build_ledger_data(portfolio_path)
        if portfolio_path
        else build_ledger_data_from_portfolio(portfolio_data)
    )

    holding_lookup = {}
    for holding in normalized_holdings:
        key = (holding["market"], holding["证券名称"])
        holding_lookup.setdefault(key, []).append(holding)

    results = []
    for market_code, market in output_data.get("markets", {}).items():
        for holding in market.get("holdings", []):
            key = (market_code, holding["name"])
            original_holding = holding_lookup.get(key, [])
            holding_meta = original_holding.pop(0) if original_holding else {"证券代码": holding["name"], "market": market_code}
            results.append({
                "名称": holding["name"],
                "代码": holding_meta["证券代码"],
                "市场代码": holding_meta["market"],
                "市场": holding.get("market_name", market["name"]),
                "今日盈亏": holding["today_pnl"],
                "今日盈亏(CNY)": holding.get("today_pnl_cny", holding["today_pnl"]),
                "累计盈亏率": holding["total_pct"],
                "币种": holding.get("unit", market["unit"]),
            })
    return output_data, pd.DataFrame(results), source_label


def format_sector_pct(value):
    pct = float(value)
    return f"{pct:+.2f}%"


def print_module_error(title, message):
    print(f"\n{Colors.YELLOW}{Colors.BOLD}⚠️ {title}{Colors.ENDC}")
    print(f"  {message}")


def add_status(statuses, module, state, message):
    statuses.append({"module": module, "state": state, "message": message})


def render_status_summary(statuses):
    status_style = {
        "成功": Colors.GREEN,
        "降级": Colors.YELLOW,
        "失败": Colors.RED,
    }
    print(f"\n{Colors.CYAN}{Colors.BOLD}🧾 执行状态摘要{Colors.ENDC}")
    for item in statuses:
        color = status_style.get(item["state"], Colors.WHITE)
        print(f"  - {item['module']}: {color}{item['state']}{Colors.ENDC} | {item['message']}")


def normalize_value(value):
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return round(value, 4)
    return value


def normalize_object(obj):
    if isinstance(obj, dict):
        return {key: normalize_object(value) for key, value in obj.items()}
    if isinstance(obj, list):
        return [normalize_object(item) for item in obj]
    return normalize_value(obj)


def dataframe_to_records(df):
    if df is None or df.empty:
        return []
    return [{key: normalize_value(value) for key, value in row.items()} for row in df.to_dict(orient="records")]


def build_report_payload(
    portfolio_source,
    indices,
    market_sentiment,
    sectors,
    ledger_output,
    portfolio_df,
    technical_signals,
    technical_summaries,
    statuses,
):
    status_counts = {"成功": 0, "降级": 0, "失败": 0}
    for item in statuses:
        state = item["state"]
        status_counts[state] = status_counts.get(state, 0) + 1

    total_pnl_cny = None
    if ledger_output:
        total_pnl_cny = normalize_value(ledger_output.get("summary", {}).get("total_pnl_cny"))

    return {
        "schema_version": "1.0",
        "meta": {
            "version": VERSION,
            "portfolio_source": portfolio_source,
        },
        "summary": {
            "status_counts": status_counts,
            "portfolio_count": 0 if portfolio_df is None else len(portfolio_df.index),
            "technical_signal_count": len(technical_signals),
            "total_pnl_cny": total_pnl_cny,
        },
        "indices": dataframe_to_records(indices),
        "market_sentiment": normalize_object(market_sentiment or {}),
        "sectors": normalize_object(sectors or []),
        "ledger": normalize_object(ledger_output or {}),
        "portfolio_records": dataframe_to_records(portfolio_df),
        "technical_signals": normalize_object(technical_signals),
        "technical_summaries": technical_summaries,
        "statuses": normalize_object(statuses),
    }


def render_json_channel(payload):
    print("\n## JSON")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def detect_technical_signals(indicator_df):
    if indicator_df is None or indicator_df.empty:
        return []

    last = indicator_df.iloc[-1]
    prev = indicator_df.iloc[-2] if len(indicator_df) > 1 else last
    signals = []

    def add_signal(title, message, score, bias):
        signals.append((title, message, score, bias))

    if prev["Close"] <= prev["MA20"] and last["Close"] > last["MA20"]:
        add_signal("上穿 MA20", "收盘价上穿 MA20，中期趋势转强", 3, "bullish")
    elif prev["Close"] >= prev["MA20"] and last["Close"] < last["MA20"]:
        add_signal("跌破 MA20", "收盘价跌破 MA20，中期趋势转弱", 3, "bearish")

    if prev["MA5"] <= prev["MA20"] and last["MA5"] > last["MA20"]:
        add_signal("MA 金叉", "MA5 上穿 MA20，短线形成金叉", 3, "bullish")
    elif prev["MA5"] >= prev["MA20"] and last["MA5"] < last["MA20"]:
        add_signal("MA 死叉", "MA5 下穿 MA20，短线形成死叉", 3, "bearish")

    if prev["MACD"] <= 0 < last["MACD"]:
        add_signal("MACD 翻红", "MACD 柱由负转正，动能回暖", 2, "bullish")
    elif prev["MACD"] >= 0 > last["MACD"]:
        add_signal("MACD 翻绿", "MACD 柱由正转负，动能转弱", 2, "bearish")

    if prev["Trend"] != last["Trend"]:
        if "向上" in last["Trend"]:
            add_signal("SAR 转多", "SAR 由持币切换为持股信号", 3, "bullish")
        else:
            add_signal("SAR 转空", "SAR 由持股切换为持币信号", 3, "bearish")

    if prev["Close"] <= prev["UP"] and last["Close"] > last["UP"]:
        add_signal("突破上轨", "收盘价突破布林上轨，波动显著放大", 2, "bullish")
    elif prev["Close"] >= prev["DN"] and last["Close"] < last["DN"]:
        add_signal("跌破下轨", "收盘价跌破布林下轨，短线承压", 2, "bearish")

    if prev["RSI6"] < 20 <= last["RSI6"]:
        add_signal("RSI 脱离超卖", "RSI6 从超卖区回升，存在反弹迹象", 2, "bullish")
    elif prev["RSI6"] > 80 >= last["RSI6"]:
        add_signal("RSI 脱离超买", "RSI6 从超买区回落，短线热度降温", 2, "bearish")
    elif last["RSI6"] < 20:
        add_signal("RSI 超卖", "RSI6 仍处于超卖区，关注反弹", 1, "bullish")
    elif last["RSI6"] > 80:
        add_signal("RSI 超买", "RSI6 仍处于超买区，注意回调", 1, "bearish")

    if last["J"] > 100:
        add_signal("KDJ 触顶", "KDJ.J 高于 100，短线偏热", 1, "bearish")
    elif last["J"] < 0:
        add_signal("KDJ 触底", "KDJ.J 低于 0，短线偏冷", 1, "bullish")

    unique_signals = []
    seen = set()
    for title, message, score, bias in sorted(signals, key=lambda item: item[2], reverse=True):
        if title in seen:
            continue
        seen.add(title)
        unique_signals.append({"title": title, "message": message, "score": score, "bias": bias})
    return unique_signals


def fetch_portfolio_technical_signals(df_portfolio, verbose=False):
    if df_portfolio is None or df_portfolio.empty:
        return []

    anomalies = []
    for _, holding in df_portfolio.iterrows():
        symbol = holding["代码"]
        market_code = holding["市场代码"]
        try:
            indicator_df = fetch_indicator_dataframe(
                symbol,
                market=market_code,
                period="day",
                limit=TECH_REVIEW_LIMIT,
                indicators=["ma", "macd", "rsi", "kdj", "boll", "sar"],
                indicator_params=TECH_INDICATOR_PARAMS,
            )
            signals = detect_technical_signals(indicator_df)
            if not signals:
                continue
            top_signals = signals[:3]
            bullish_score = sum(signal["score"] for signal in top_signals if signal["bias"] == "bullish")
            bearish_score = sum(signal["score"] for signal in top_signals if signal["bias"] == "bearish")
            anomalies.append({
                "名称": holding["名称"],
                "代码": symbol,
                "市场": holding["市场"],
                "信号": top_signals,
                "得分": bullish_score + bearish_score,
                "多头得分": bullish_score,
                "空头得分": bearish_score,
            })
        except Exception as exc:
            debug(f"{holding['名称']} 技术面扫描失败: {exc}", verbose)

    return sorted(anomalies, key=lambda item: item["得分"], reverse=True)


def summarize_technical_signals(technical_signals):
    if not technical_signals:
        return []

    bullish_candidates = [item for item in technical_signals if item["多头得分"] > item["空头得分"]]
    bearish_candidates = [item for item in technical_signals if item["空头得分"] > item["多头得分"]]
    summaries = []

    if bullish_candidates:
        strongest_bull = max(bullish_candidates, key=lambda item: (item["多头得分"], -item["空头得分"], item["得分"]))
        summaries.append(f"今日最强转多：{strongest_bull['名称']}（{strongest_bull['代码']}），多头信号 {strongest_bull['多头得分']} 分")

    if bearish_candidates:
        weakest_bear = max(bearish_candidates, key=lambda item: (item["空头得分"], -item["多头得分"], item["得分"]))
        summaries.append(f"今日最弱转空：{weakest_bear['名称']}（{weakest_bear['代码']}），空头信号 {weakest_bear['空头得分']} 分")

    if not summaries:
        top_item = technical_signals[0]
        summaries.append(f"今日异动最集中：{top_item['名称']}（{top_item['代码']}），综合信号 {top_item['得分']} 分")

    return summaries


def build_signal_commentary(signal_item):
    bullish_score = signal_item["多头得分"]
    bearish_score = signal_item["空头得分"]
    titles = {signal["title"] for signal in signal_item["信号"]}

    if bullish_score >= 4 and bearish_score == 0:
        trend_clause = "趋势转强"
    elif bearish_score >= 4 and bullish_score == 0:
        trend_clause = "趋势转弱"
    elif bullish_score > bearish_score:
        trend_clause = "多头信号占优"
    elif bearish_score > bullish_score:
        trend_clause = "空头信号占优"
    else:
        trend_clause = "多空信号交织"

    heat_clause = None
    if "突破上轨" in titles or "RSI 超买" in titles or "KDJ 触顶" in titles:
        heat_clause = "短线偏热"
    elif "跌破下轨" in titles or "RSI 超卖" in titles or "KDJ 触底" in titles:
        heat_clause = "短线偏冷"

    if "MA 金叉" in titles or "上穿 MA20" in titles or "SAR 转多" in titles:
        action_clause = "适合观察回踩确认"
    elif "MA 死叉" in titles or "跌破 MA20" in titles or "SAR 转空" in titles:
        action_clause = "宜优先观察支撑与仓位控制"
    elif "MACD 翻红" in titles:
        action_clause = "可继续跟踪动能延续性"
    elif "MACD 翻绿" in titles:
        action_clause = "需警惕动能进一步转弱"
    elif bullish_score > bearish_score:
        action_clause = "可继续跟踪右侧确认"
    elif bearish_score > bullish_score:
        action_clause = "更适合等待止跌信号"
    else:
        action_clause = "建议等待更明确的方向确认"

    clauses = [trend_clause]
    if heat_clause:
        clauses.append(heat_clause)
    clauses.append(action_clause)
    return "，".join(clauses) + "。"


def main(argv=None):
    args = parse_args(argv)
    statuses = []
    indices = pd.DataFrame()
    market_sentiment = None
    sectors = []
    ledger_output = {}
    portfolio_df = pd.DataFrame()
    portfolio_source = None
    technical_signals = []
    technical_summaries = []
    terminal_stream = io.StringIO() if args.json_only else None
    output_context = contextlib.redirect_stdout(terminal_stream) if args.json_only else contextlib.nullcontext()

    with output_context:
        print(f"\n{Colors.BOLD}{'='*30} 📈 今日深度复盘报告 ({VERSION}) {'='*30}{Colors.ENDC}")

        try:
            indices = fetch_market_indices()
            colorful_print(indices)
            index_count = 0 if indices is None else len(indices.index)
            add_status(statuses, "指数温度计", "成功", f"共享核心加载成功，返回 {index_count} 条指数数据")
        except Exception as exc:
            print_module_error("指数温度计", str(exc))
            add_status(statuses, "指数温度计", "失败", str(exc))
            debug(f"指数温度计失败: {exc}", args.verbose)

        try:
            sent = fetch_market_sentiment()
            market_sentiment = sent
            print(f"\n{Colors.CYAN}{Colors.BOLD}🌡️ 全场情绪{Colors.ENDC}")
            print(f"  涨跌分布: {Colors.RED}涨 {sent['up']} 家{Colors.ENDC} | {Colors.GREEN}跌 {sent['down']} 家{Colors.ENDC} | 平 {sent['flat']} 家")
            print(f"  两市成交: {Colors.WHITE}{sent['amount']:.2f} 亿元{Colors.ENDC}")
            add_status(statuses, "全场情绪", "成功", "涨跌分布与成交额获取成功")
        except Exception as exc:
            print_module_error("全场情绪", str(exc))
            add_status(statuses, "全场情绪", "失败", str(exc))
            debug(f"全场情绪失败: {exc}", args.verbose)

        try:
            sectors = fetch_top_sectors()
            print(f"\n{Colors.CYAN}{Colors.BOLD}🔥 板块热力 (Top 3 领涨赛道){Colors.ENDC}")
            for sector in sectors[:3]:
                print(f"  - {sector['name']:　<6} 涨幅: {Colors.RED}{format_sector_pct(sector['pct'])}{Colors.ENDC}")
            add_status(statuses, "板块热力", "成功", f"返回 {min(len(sectors), 3)} 条板块数据")
        except Exception as exc:
            print_module_error("板块热力", str(exc))
            add_status(statuses, "板块热力", "失败", str(exc))
            debug(f"板块热力失败: {exc}", args.verbose)

        try:
            ledger_output, df_p, source_label = fetch_portfolio_data(args.portfolio, args.file)
            portfolio_df = df_p.copy()
            portfolio_source = source_label
            debug(f"持仓来源: {source_label}", args.verbose)
            if df_p.empty:
                print_module_error("持仓深度分析", "持仓为空，跳过榜单与对账单输出")
                add_status(statuses, "持仓深度分析", "降级", f"{source_label} 无有效持仓")
            else:
                print(f"\n{Colors.CYAN}{Colors.BOLD}🚩 持仓深度分析 (Top 3 上涨 vs Top 3 下跌){Colors.ENDC}")
                df_p = df_p.sort_values("今日盈亏(CNY)", ascending=False)
                total_pnl = ledger_output["summary"]["total_pnl_cny"]
                top_3 = df_p.head(3)
                bottom_3 = df_p.tail(3).iloc[::-1]

                print(f"  {Colors.RED}▲ 今日涨幅榜前三：{Colors.ENDC}")
                for _, row in top_3.iterrows():
                    print(f"    {row['名称']:　<5} [{row['市场']}] 今日:{Colors.RED}{row['今日盈亏']:>+10.2f} {row['币种']}{Colors.ENDC} | 折算:{Colors.WHITE}{row['今日盈亏(CNY)']:>+10.2f} 元{Colors.ENDC} | 累计盈亏率:{Colors.WHITE}{row['累计盈亏率']:>+7.2f}%{Colors.ENDC}")

                print(f"  {Colors.GREEN}▼ 今日跌幅榜前三：{Colors.ENDC}")
                for _, row in bottom_3.iterrows():
                    print(f"    {row['名称']:　<5} [{row['市场']}] 今日:{Colors.GREEN}{row['今日盈亏']:>+10.2f} {row['币种']}{Colors.ENDC} | 折算:{Colors.WHITE}{row['今日盈亏(CNY)']:>+10.2f} 元{Colors.ENDC} | 累计盈亏率:{Colors.WHITE}{row['累计盈亏率']:>+7.2f}%{Colors.ENDC}")

                print(f"\n{Colors.CYAN}{Colors.BOLD}📄 全量持仓对账单{Colors.ENDC}")
                for market in ledger_output.get("markets", {}).values():
                    print(f"\n  {Colors.WHITE}{Colors.BOLD}{market['name']} {market['date']} {market['status']}{Colors.ENDC}")
                    print(f"  {'名称':　<6} | {'今日浮盈':^18} | {'折算人民币':^12} | {'累计盈亏率':^10}")
                    print("  " + "-" * 64)
                    for holding in market["holdings"]:
                        color = Colors.RED if holding["today_pnl"] > 0 else Colors.GREEN if holding["today_pnl"] < 0 else Colors.WHITE
                        print(f"  {holding['name']:　<6} | {color}{holding['today_pnl']:>+10.2f} {holding['unit']}{Colors.ENDC} | {holding['today_pnl_cny']:>+10.2f} 元 | {holding['total_pct']:>+10.2f}%")

                print(f"\n{Colors.YELLOW}{Colors.BOLD}💰 今日总计浮盈：{Colors.RED if total_pnl > 0 else Colors.GREEN}{total_pnl:>+12.2f} 元{Colors.ENDC}")
                add_status(statuses, "持仓深度分析", "成功", f"来源 {source_label}，共 {len(df_p.index)} 条持仓")

                technical_signals = fetch_portfolio_technical_signals(df_p, args.verbose)
                if technical_signals:
                    display_signals = technical_signals[: max(args.tech_top_n, 1)]
                    summaries = summarize_technical_signals(technical_signals)
                    technical_summaries = summaries
                    print(f"\n{Colors.CYAN}{Colors.BOLD}🧭 持仓技术面异动{Colors.ENDC}")
                    print(f"  仅展示前 {len(display_signals)} 个异动最明显的持仓")
                    for summary in summaries:
                        print(f"  - {summary}")
                    for item in display_signals:
                        signal_titles = " / ".join(signal["title"] for signal in item["信号"])
                        print(f"  {item['名称']:　<6} [{item['市场']}] {Colors.WHITE}{item['代码']}{Colors.ENDC} → {signal_titles}")
                        print(f"    结论：{build_signal_commentary(item)}")
                        for signal in item["信号"]:
                            print(f"    - {signal['message']}")
                    add_status(statuses, "持仓技术面异动", "成功", f"识别出 {len(technical_signals)} 条持仓异动，展示前 {len(display_signals)} 条")
                else:
                    print(f"\n{Colors.CYAN}{Colors.BOLD}🧭 持仓技术面异动{Colors.ENDC}")
                    print("  未发现明确的技术面异动信号。")
                    add_status(statuses, "持仓技术面异动", "降级", "已扫描持仓，但未识别到明确异动")
        except FileNotFoundError as exc:
            state = "失败" if args.portfolio or args.file else "降级"
            print_module_error("持仓深度分析", str(exc))
            add_status(statuses, "持仓深度分析", state, str(exc))
            add_status(statuses, "持仓技术面异动", state, str(exc))
            debug(f"持仓深度分析失败: {exc}", args.verbose)
        except Exception as exc:
            print_module_error("持仓深度分析", str(exc))
            add_status(statuses, "持仓深度分析", "失败", str(exc))
            add_status(statuses, "持仓技术面异动", "失败", str(exc))
            debug(f"持仓深度分析失败: {exc}", args.verbose)

        print(f"\n{Colors.YELLOW}{Colors.BOLD}💡 Redhood 今日原因分析 (技术面 & 资讯面){Colors.ENDC}")
        print("  [AI 正在对表现最极端的个股进行深度成因剖析...]")
        add_status(statuses, "原因分析", "成功", "AI 分析占位已输出")

        render_status_summary(statuses)
    payload = build_report_payload(
        portfolio_source=portfolio_source,
        indices=indices,
        market_sentiment=market_sentiment,
        sectors=sectors,
        ledger_output=ledger_output,
        portfolio_df=portfolio_df,
        technical_signals=technical_signals,
        technical_summaries=technical_summaries,
        statuses=statuses,
    )
    if not args.json_only:
        if not args.terminal_only:
            render_json_channel(payload)
        print(f"\n{Colors.BOLD}{'='*80}{Colors.ENDC}\n")
    else:
        render_json_channel(payload)
    return statuses


if __name__ == "__main__":
    main()
