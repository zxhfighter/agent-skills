#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import argparse
import json
import pandas as pd
import logging

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

from invest_core.data_utils.symbol import infer_market
from invest_core.portfolio_ledger import batch_get_quotes, load_portfolio, normalize_portfolio

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='获取股票实时行情')
    parser.add_argument('symbols', nargs='*', help='股票代码 (如: 600519 BABA 00700 003095)')
    parser.add_argument('--market', default='CN', choices=['CN', 'HK', 'US', 'FUND', 'AUTO'], help='默认市场')
    parser.add_argument('--portfolio', help='持仓文件路径 (JSON)')
    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument('--json', '--json-only', dest='json_only', action='store_true', help='仅输出标准 JSON')
    output_group.add_argument('--table-only', action='store_true', help='仅输出终端表格')
    parser.add_argument('--raw', action='store_true', help='原始 DataFrame 输出')
    return parser.parse_args(argv)


def load_portfolio_requests(portfolio_path):
    if not os.path.exists(portfolio_path):
        raise FileNotFoundError(f"持仓文件不存在: {portfolio_path}")

    portfolio = load_portfolio(portfolio_path)
    holdings = normalize_portfolio(portfolio)
    return [
        {
            "证券代码": holding["证券代码"],
            "market": holding["market"],
            "证券名称": holding["证券名称"],
        }
        for holding in holdings
    ]


def build_symbol_requests(symbols, market):
    requests = []
    for symbol in symbols:
        resolved_market = market
        if market.upper() == "AUTO":
            resolved_market = infer_market(symbol)
        requests.append({
            "证券代码": symbol,
            "market": resolved_market,
            "证券名称": symbol,
        })
    return requests


def fetch_quote_rows(query_requests):
    quotes = batch_get_quotes(query_requests)
    results = []

    for request in query_requests:
        symbol = request["证券代码"]
        market = request["market"]
        quote = quotes.get(symbol)
        if not quote:
            results.append({
                "Market": market,
                "Symbol": symbol,
                "Name": request.get("证券名称", symbol),
                "error": "未获取到行情数据",
            })
            continue

        row = dict(quote)
        row.setdefault("Market", market)
        row.setdefault("Symbol", symbol)
        row.setdefault("Name", request.get("证券名称", symbol))
        results.append(row)

    return results


def normalize_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            return value
    return value


def normalize_record(record):
    return {key: normalize_value(value) for key, value in record.items()}


def build_quote_payload(results, symbols, market, portfolio, output_mode):
    normalized_records = [normalize_record(record) for record in results]
    markets = sorted({record.get("Market") for record in normalized_records if record.get("Market")})
    error_count = sum(1 for record in normalized_records if record.get("error"))
    return {
        "schema_version": "1.0",
        "meta": {
            "symbols": list(symbols),
            "market": market,
            "portfolio": portfolio,
            "output_mode": output_mode,
        },
        "summary": {
            "row_count": len(normalized_records),
            "success_count": len(normalized_records) - error_count,
            "error_count": error_count,
            "markets": markets,
        },
        "records": normalized_records,
    }


def render_json_channel(payload):
    print("## JSON")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def render_table_channel(results):
    df = pd.DataFrame(results)
    pd.set_option('display.unicode.ambiguous_as_wide', True)
    pd.set_option('display.unicode.east_asian_width', True)
    pd.set_option('display.width', 1000)
    print(df.to_string(index=False))


def main(argv=None):
    args = parse_args(argv)
    query_requests = []

    if args.portfolio:
        try:
            query_requests.extend(load_portfolio_requests(os.path.expanduser(args.portfolio)))
        except Exception as exc:
            logger.error(f"读取持仓文件失败: {exc}")

    query_requests.extend(build_symbol_requests(args.symbols, args.market))

    if not query_requests:
        print("请提供股票代码或持仓文件")
        return 1

    results = fetch_quote_rows(query_requests)

    if not results:
        print("未获取到行情数据")
        return 1

    if args.json_only:
        output_mode = "json-only"
    elif args.table_only:
        output_mode = "table-only"
    else:
        output_mode = "default"
    payload = build_quote_payload(
        results=results,
        symbols=args.symbols,
        market=args.market,
        portfolio=args.portfolio,
        output_mode=output_mode,
    )
    has_success = payload["summary"]["success_count"] > 0

    if args.json_only:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif args.table_only:
        render_table_channel(results)
    else:
        render_table_channel(results)
        render_json_channel(payload)
    return 0 if has_success else 1


if __name__ == "__main__":
    raise SystemExit(main())
