#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import argparse
import json
import math
import pandas as pd
import os

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

from invest_core.data_utils.symbol import infer_market
from invest_core.data_utils.kline_loader import load_kline_from_file, load_kline_from_stdin
from invest_core.indicator_pipeline import DEFAULT_INDICATORS, fetch_indicator_dataframe, build_indicator_dataframe

DEFAULT_INDICATOR_PARAMS = {
    "ma": {"periods": (5, 10, 20, 60, 120, 250)},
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


def dataframe_to_records(final_df):
    records = []
    for row in final_df.to_dict(orient="records"):
        records.append({key: normalize_value(value) for key, value in row.items()})
    return records


def build_payload(symbol, market, period, limit, final_df, indicator_columns):
    return {
        "schema_version": "1.0",
        "meta": {
            "symbol": symbol,
            "market": market,
            "period": period,
            "limit": limit,
        },
        "summary": {
            "row_count": len(final_df),
            "column_count": len(final_df.columns),
            "indicator_columns": indicator_columns,
        },
        "records": dataframe_to_records(final_df),
    }


def render_table_channel(final_df):
    pd.set_option('display.unicode.ambiguous_as_wide', True)
    pd.set_option('display.unicode.east_asian_width', True)
    pd.set_option('display.width', 1000)
    pd.set_option('display.max_columns', None)

    print("\n" + "🚀 全量指标合并完成 快照 (最近 5 条):")
    print("=" * 120)
    print(final_df.tail(5).to_string(index=False))
    print("=" * 120)
    print(f"📊 字段总数: {len(final_df.columns)} | 总记录数: {len(final_df)}")


def render_json_channel(payload):
    print("\n## JSON")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def fetch_and_merge_all(symbol, market='AUTO', period='day', limit=100, df=None):
    if df is None:
        if market.upper() == 'AUTO':
            market = infer_market(symbol)

        print(f"📊 正在构建 {market}:{symbol} 的全量指标大宽表 ({period}周期, 样本数:{limit})...")

        final_df = fetch_indicator_dataframe(
            symbol,
            market=market,
            period=period,
            limit=limit,
            indicators=DEFAULT_INDICATORS,
            indicator_params=DEFAULT_INDICATOR_PARAMS,
        )
    else:
        print(f"📊 正在构建全量指标大宽表 (样本数:{limit})...")
        final_df = build_indicator_dataframe(
            df,
            indicators=DEFAULT_INDICATORS,
            indicator_params=DEFAULT_INDICATOR_PARAMS,
        )
        
        if final_df is not None and len(final_df) > limit:
            final_df = final_df.tail(limit).reset_index(drop=True)

    if final_df is None or final_df.empty:
        return None

    indicator_columns = [column for column in final_df.columns if column not in ["Date", "Open", "High", "Low", "Close", "Volume"]]
    print(f"  ✅ 已加载基础K线: {['Date', 'Open', 'High', 'Low', 'Close', 'Volume']}")
    print(f"  ✅ 已计算指标族: {DEFAULT_INDICATORS}")
    print(f"  ✅ 指标字段数: {len(indicator_columns)}")

    final_df = final_df.sort_values(by='Date').reset_index(drop=True)
    payload = build_payload(symbol, market, period, limit, final_df, indicator_columns)
    return {
        "table": final_df,
        "json": payload,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='OpenClaw 全量指标合并工具 (数据底座)')
    parser.add_argument('symbol', nargs='?', help='股票代码 (如: 600519, AAPL)，当 source=api 时必填')
    parser.add_argument('--market', type=str, choices=['CN', 'HK', 'US', 'AUTO'], default='AUTO')
    parser.add_argument('--period', type=str, choices=['day', 'week', 'month'], default='day')
    parser.add_argument('--limit', type=int, default=100, help='获取的历史数据长度，默认 100')
    parser.add_argument('--output', type=str, default=None, help='导出为 CSV 文件名')
    parser.add_argument('--source', type=str, choices=['api', 'file', 'stdin'], default='api',
                        help='数据来源: api(腾讯API), file(本地文件), stdin(标准输入)')
    parser.add_argument('--data-file', type=str, help='当 source=file 时，指定 JSON 文件路径')
    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument('--json-only', action='store_true', help='仅输出 JSON channel')
    output_group.add_argument('--table-only', action='store_true', help='仅输出表格 channel')
    
    args = parser.parse_args(argv)
    
    kline_df = None
    
    if args.source == 'stdin':
        kline_list = load_kline_from_stdin()
        if kline_list is None:
            print("❌ 从 stdin 读取数据失败，请检查输入格式")
            sys.exit(1)
        kline_df = pd.DataFrame(kline_list)
    elif args.source == 'file':
        if not args.data_file:
            print("❌ 使用 --source file 时，必须指定 --data-file")
            sys.exit(1)
        kline_list = load_kline_from_file(args.data_file)
        if kline_list is None:
            print("❌ 从文件读取数据失败")
            sys.exit(1)
        kline_df = pd.DataFrame(kline_list)
    
    if kline_df is None:
        report = fetch_and_merge_all(
            args.symbol or "Unknown",
            args.market,
            args.period,
            args.limit,
        )
    else:
        report = fetch_and_merge_all(
            args.symbol or "Unknown",
            args.market,
            args.period,
            args.limit,
            df=kline_df,
        )

    if report is not None:
        if args.json_only:
            render_json_channel(report["json"])
        else:
            render_table_channel(report["table"])
            if not args.table_only:
                render_json_channel(report["json"])

        if args.output:
            report["table"].to_csv(args.output, index=False)
            print(f"💾 数据已成功导出至: {args.output}")
        return 0
    else:
        print("❌ 未能生成合并数据，请检查网络或股票代码。")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
