#!/usr/bin/env python3
"""Preflight validation for stock-historical-kline."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys


def validate_inputs(symbol: str, market: str, period: str, limit: int, output: str, cache_ttl: int | None) -> dict:
    errors: list[str] = []

    if not symbol or not str(symbol).strip():
        errors.append("symbol 不能为空。")
    if market not in {"CN", "HK", "US", "AUTO"}:
        errors.append(f"market 不合法: {market}")
    if period not in {"day", "week", "month"}:
        errors.append(f"period 不合法: {period}")
    if limit <= 0:
        errors.append("limit 必须大于 0。")
    if output not in {"text", "json"}:
        errors.append(f"output 不合法: {output}")
    if cache_ttl is not None and cache_ttl < 0:
        errors.append("cache_ttl 不能为负数。")

    return {"ok": len(errors) == 0, "errors": errors}


def validate_imports() -> dict:
    errors: list[str] = []
    for module_name in ["pandas", "requests"]:
        try:
            importlib.import_module(module_name)
        except ImportError as exc:
            errors.append(f"{module_name} 导入失败: {exc}")

    current_dir = os.path.dirname(os.path.abspath(__file__))

    for module_name in ["invest_core.kline_service", "invest_core.data_utils.symbol"]:
        try:
            importlib.import_module(module_name)
        except ImportError as exc:
            errors.append(f"{module_name} 导入失败: {exc}")

    return {"ok": len(errors) == 0, "errors": errors}


def print_report(import_result: dict, input_result: dict, args: argparse.Namespace) -> None:
    ok = import_result["ok"] and input_result["ok"]
    status = "PASS" if ok else "FAIL"
    print(f"{status}: stock-historical-kline preflight")
    print(
        json.dumps(
            {
                "ok": ok,
                "inputs": {
                    "symbol": args.symbol,
                    "market": args.market,
                    "period": args.period,
                    "limit": args.limit,
                    "output": args.output,
                    "cache_ttl": args.cache_ttl,
                },
                "imports": import_result,
                "validation": input_result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 stock-historical-kline 的运行前置条件。")
    parser.add_argument("--symbol", required=True, help="股票代码")
    parser.add_argument("--market", default="AUTO", choices=["CN", "HK", "US", "AUTO"])
    parser.add_argument("--period", default="day", choices=["day", "week", "month"])
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--output", default="text", choices=["text", "json"])
    parser.add_argument("--cache-ttl", type=int, default=None)
    args = parser.parse_args(argv)

    import_result = validate_imports()
    input_result = validate_inputs(
        symbol=args.symbol,
        market=args.market,
        period=args.period,
        limit=args.limit,
        output=args.output,
        cache_ttl=args.cache_ttl,
    )
    print_report(import_result, input_result, args)
    return 0 if import_result["ok"] and input_result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
