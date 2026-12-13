#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import json
import argparse

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

import pandas as pd
from invest_core.kline_service import fetch_kline_dataframe
from invest_core.data_utils.symbol import (
    infer_market as core_infer_market,
    format_symbol_for_tencent as core_format_symbol_for_tencent,
)


def infer_market(symbol):
    return core_infer_market(symbol)


def format_symbol_for_tencent(symbol, market):
    return core_format_symbol_for_tencent(symbol, market)


def fetch_kline_data(symbol, market="AUTO", period="day", limit=30, fq="qfq", use_cache=True, cache_ttl=None):
    """
    拉取特定股票、特定周期的历史 K 线数据
    
    Args:
        symbol: 股票代码
        market: 市场类型 (CN/HK/US/AUTO)
        period: K 线周期 (day/week/month)
        limit: 获取的数据点数
        fq: 复权类型 (qfq/hfq/空字符串)
    
    Returns:
        pd.DataFrame: 包含 Date, Open, Close, High, Low, Volume 列
        dict: 错误信息 {"error": "..."}
    """
    return fetch_kline_dataframe(
        symbol,
        market=market,
        period=period,
        limit=limit,
        fq=fq,
        use_cache=use_cache,
        cache_ttl=cache_ttl,
    )


def normalize_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            return value
    return value


def dataframe_to_records(dataframe):
    records = []
    for row in dataframe.to_dict(orient="records"):
        records.append({key: normalize_value(value) for key, value in row.items()})
    return records


def build_meta(symbol, market, period, limit, fq, use_cache, cache_ttl):
    normalized_symbol = str(symbol).strip()
    resolved_market = infer_market(normalized_symbol) if market == "AUTO" else market
    return {
        "symbol": normalized_symbol,
        "requested_market": market,
        "resolved_market": resolved_market,
        "period": period,
        "limit": limit,
        "fq": fq,
        "use_cache": use_cache,
        "cache_ttl": cache_ttl,
    }


def build_json_payload(symbol, market, period, limit, fq, use_cache, cache_ttl, dataframe):
    records = dataframe_to_records(dataframe)
    date_values = [
        record.get("Date")
        for record in records
        if record.get("Date") not in (None, "")
    ]
    return {
        "schema_version": "1.0",
        "meta": build_meta(symbol, market, period, limit, fq, use_cache, cache_ttl),
        "summary": {
            "row_count": len(records),
            "columns": list(dataframe.columns),
            "date_range": {
                "start": date_values[0] if date_values else None,
                "end": date_values[-1] if date_values else None,
            },
        },
        "records": records,
    }


def build_error_payload(symbol, market, period, limit, fq, use_cache, cache_ttl, error_message):
    return {
        "schema_version": "1.0",
        "meta": build_meta(symbol, market, period, limit, fq, use_cache, cache_ttl),
        "error": error_message,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='获取股票历史 K 线数据')
    parser.add_argument('symbol', type=str, help='股票代码 (如: 600519, BABA, 00700)')
    parser.add_argument('--market', type=str, choices=['CN', 'HK', 'US', 'AUTO'], default='AUTO')
    parser.add_argument('--period', type=str, choices=['day', 'week', 'month'], default='day')
    parser.add_argument('--limit', type=int, default=30, help='获取的数据点数，默认 30')
    parser.add_argument('--fq', type=str, choices=['qfq', 'hfq', ''], default='qfq', help='复权类型: qfq(前复权), hfq(后复权), 空字符串(不复权)')
    parser.add_argument('--output', type=str, choices=['text', 'json'], default='text', help='输出格式')
    parser.add_argument('--no-cache', action='store_true', help='禁用文件缓存')
    parser.add_argument('--cache-ttl', type=int, default=None, help='缓存 TTL（秒），覆盖默认配置')

    args = parser.parse_args(argv)

    result = fetch_kline_data(
        args.symbol,
        market=args.market,
        period=args.period,
        limit=args.limit,
        fq=args.fq,
        use_cache=not args.no_cache,
        cache_ttl=args.cache_ttl
    )

    if isinstance(result, dict) and "error" in result:
        if args.output == 'json':
            print(json.dumps(
                build_error_payload(
                    args.symbol,
                    args.market,
                    args.period,
                    args.limit,
                    args.fq,
                    not args.no_cache,
                    args.cache_ttl,
                    result["error"],
                ),
                ensure_ascii=False,
                indent=2,
            ))
        else:
            print(json.dumps(result, ensure_ascii=False))
        return 1

    if not isinstance(result, pd.DataFrame):
        error_payload = build_error_payload(
            args.symbol,
            args.market,
            args.period,
            args.limit,
            args.fq,
            not args.no_cache,
            args.cache_ttl,
            "Unknown error",
        )
        print(json.dumps(error_payload if args.output == 'json' else {"error": "Unknown error"}, ensure_ascii=False, indent=2 if args.output == 'json' else None))
        return 1

    if args.output == 'json':
        print(json.dumps(
            build_json_payload(
                args.symbol,
                args.market,
                args.period,
                args.limit,
                args.fq,
                not args.no_cache,
                args.cache_ttl,
                result,
            ),
            ensure_ascii=False,
            indent=2,
        ))
    else:
        pd.set_option('display.unicode.ambiguous_as_wide', True)
        pd.set_option('display.unicode.east_asian_width', True)
        pd.set_option('display.width', 1000)
        print(result.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
