#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import json
import math
import pandas as pd
import sys
import os

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

from invest_core.data_utils.symbol import infer_market
from invest_core.indicator_pipeline import fetch_indicator_dataframe

HEALTH_CHECK_INDICATOR_PARAMS = {
    "ma": {"periods": (5, 10, 20, 60), "calc_type": "MA"},
}

REPORT_COLUMNS = [
    "Date",
    "Close",
    "DIF",
    "DEA",
    "MACD",
    "Vol(万)",
    "RSI6",
    "MA5",
    "MA20",
    "K",
    "D",
    "J",
    "BOLL_UP",
    "BOLL_DN",
    "OBV(万)",
    "ATR",
    "SAR",
    "SAR_Trend",
]


def build_report_dataframe(full_df):
    report_df = full_df[["Date", "Close", "DIF", "DEA", "MACD"]].copy()
    report_df["Vol(万)"] = (full_df["Volume"] / 10000.0).round(2)
    report_df["RSI6"] = full_df["RSI6"]
    report_df["MA5"] = full_df["MA5"]
    report_df["MA20"] = full_df["MA20"]
    report_df["K"] = full_df["K"]
    report_df["D"] = full_df["D"]
    report_df["J"] = full_df["J"]
    report_df["BOLL_UP"] = full_df["UP"]
    report_df["BOLL_DN"] = full_df["DN"]
    report_df["OBV(万)"] = full_df["OBV(万)"]
    report_df["ATR"] = full_df["ATR"]
    report_df["SAR"] = full_df["SAR"]
    report_df["SAR_Trend"] = full_df["Trend"]
    return report_df[REPORT_COLUMNS]


def build_diagnosis(report_df):
    last = report_df.iloc[-1]
    prev = report_df.iloc[-2] if len(report_df) > 1 else last

    score = 0
    reasons = []

    if last["Close"] > last["MA20"]:
        score += 1
        reasons.append("✅ 股价在 20 日线之上，中期趋势向上")
    else:
        score -= 1
        reasons.append("❌ 股价跌破 20 日线，中期走弱")

    if last["MACD"] > 0:
        score += 1
        if last["MACD"] > prev["MACD"]:
            reasons.append("✅ MACD 红柱增长，多头动能增强")
    else:
        score -= 1
        reasons.append("❌ MACD 处于绿柱区间，空头占优")

    if last["RSI6"] > 80:
        score -= 1
        reasons.append("⚠️ RSI6 > 80，处于超买区，谨防回调")
    elif last["RSI6"] < 20:
        score += 1
        reasons.append("🔥 RSI6 < 20，处于超卖区，存在反弹机会")

    if last["J"] > 100:
        reasons.append("⚠️ KDJ.J 指标触顶，短线随时变盘")
    elif last["J"] < 0:
        reasons.append("🔥 KDJ.J 指标触底，短线具备支撑")

    if "向上" in last["SAR_Trend"]:
        score += 1
        reasons.append("✅ SAR 指标支持持股")
    else:
        score -= 1
        reasons.append("❌ SAR 指标发出离场信号")

    advice = "观望"
    if score >= 3:
        advice = "🌟 强烈看多"
    elif score >= 1:
        advice = "👍 偏向乐观"
    elif score <= -3:
        advice = "💀 强烈看空"
    elif score <= -1:
        advice = "👎 偏向悲观"

    stop_loss = round(float(last["Close"] - 2 * last["ATR"]), 2)
    return {
        "score": score,
        "reasons": reasons,
        "advice": advice,
        "suggested_stop_loss": stop_loss,
    }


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


def dataframe_to_records(report_df):
    records = []
    for row in report_df.to_dict(orient="records"):
        records.append({key: normalize_value(value) for key, value in row.items()})
    return records


def render_table_channel(report_df):
    pd.set_option("display.unicode.ambiguous_as_wide", True)
    pd.set_option("display.unicode.east_asian_width", True)
    pd.set_option("display.width", 1000)

    print("\n" + "=" * 120)
    print(report_df.to_string(index=False))
    print("=" * 120)


def render_summary_channel(summary):
    print(f"\n🧠 Redhood 综合诊断结果 (得分: {summary['score']}):")
    for reason in summary["reasons"]:
        print(f"  {reason}")

    print(f"\n💡 操作建议: {summary['advice']}")
    print(f"🛡️ 建议风控位: {summary['suggested_stop_loss']:.2f} (买入价-2*ATR)")


def render_json_channel(payload):
    print("\n## JSON")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def get_comprehensive_report(symbol, market='AUTO', period='day', limit=5):
    if market == 'AUTO':
        market = infer_market(symbol)

    full_df = fetch_indicator_dataframe(
        symbol,
        market=market,
        period=period,
        limit=limit,
        indicators=["ma", "macd", "rsi", "kdj", "boll", "obv", "atr", "sar"],
        indicator_params=HEALTH_CHECK_INDICATOR_PARAMS,
    )

    if full_df is None or full_df.empty:
        return None

    report_df = build_report_dataframe(full_df)
    summary = build_diagnosis(report_df)
    payload = {
        "schema_version": "1.0",
        "meta": {
            "symbol": symbol,
            "market": market,
            "period": period,
            "limit": limit,
        },
        "summary": summary,
        "records": dataframe_to_records(report_df),
    }
    return {
        "table": report_df,
        "json": payload,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='OpenClaw 投资全能看板 (九剑合一)')
    parser.add_argument('symbol', type=str, help='股票代码')
    parser.add_argument('--market', type=str, choices=['CN', 'HK', 'US', 'AUTO'], default='AUTO')
    parser.add_argument('--period', type=str, default='day')
    parser.add_argument('--limit', type=int, default=5, help='展示最近几天的快照')
    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument('--json-only', action='store_true', help='仅输出 JSON channel')
    output_group.add_argument('--table-only', action='store_true', help='仅输出表格与点评 channel')

    args = parser.parse_args(argv)
    report = get_comprehensive_report(args.symbol, args.market, args.period, args.limit)
    if report is None:
        print("未获取到符合时间范围的指标数据。")
        return 1

    print(f"🚀 正在为 {report['json']['meta']['market']}:{args.symbol} 生成全能投资体检报告 ({args.period}周期)...")
    if args.json_only:
        render_json_channel(report["json"])
        return 0

    render_table_channel(report["table"])
    render_summary_channel(report["json"]["summary"])
    if not args.table_only:
        render_json_channel(report["json"])
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
