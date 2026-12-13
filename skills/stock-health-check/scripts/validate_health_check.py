#!/usr/bin/env python3
"""Preflight validation for stock-health-check."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys


ALLOWED_MARKETS = {"AUTO", "CN", "HK", "US"}
ALLOWED_PERIODS = {"day", "week", "month"}


def validate_inputs(symbol: str, market: str, period: str, limit: int) -> dict:
    errors: list[str] = []

    if not symbol or not symbol.strip():
        errors.append("symbol 不能为空。")

    if market not in ALLOWED_MARKETS:
        errors.append(f"market={market} 不合法，必须属于 {sorted(ALLOWED_MARKETS)}。")

    if period not in ALLOWED_PERIODS:
        errors.append(f"period={period} 不合法，必须属于 {sorted(ALLOWED_PERIODS)}。")

    if limit <= 0:
        errors.append("limit 必须大于 0。")

    return {"ok": len(errors) == 0, "errors": errors}


def validate_imports() -> dict:
    errors: list[str] = []
    try:
        importlib.import_module("pandas")
    except ImportError:
        errors.append("缺少依赖 pandas。")

    current_dir = os.path.dirname(os.path.abspath(__file__))

    try:
        importlib.import_module("invest_core.indicator_pipeline")
        importlib.import_module("invest_core.data_utils.symbol")
    except ImportError as exc:
        errors.append(f"core 模块导入失败: {exc}")

    return {"ok": len(errors) == 0, "errors": errors}


def print_report(import_result: dict, input_result: dict, args: argparse.Namespace) -> None:
    ok = import_result["ok"] and input_result["ok"]
    status = "PASS" if ok else "FAIL"
    print(f"{status}: stock-health-check preflight")
    print(
        json.dumps(
            {
                "ok": ok,
                "inputs": {
                    "symbol": args.symbol,
                    "market": args.market,
                    "period": args.period,
                    "limit": args.limit,
                },
                "imports": import_result,
                "validation": input_result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 stock-health-check 的运行前置条件。")
    parser.add_argument("--symbol", required=True, help="股票代码，例如 600519 或 NVDA")
    parser.add_argument("--market", default="AUTO", help="市场类型: AUTO/CN/HK/US")
    parser.add_argument("--period", default="day", help="K线周期: day/week/month")
    parser.add_argument("--limit", type=int, default=5, help="最近快照天数")
    args = parser.parse_args(argv)

    import_result = validate_imports()
    input_result = validate_inputs(args.symbol, args.market, args.period, args.limit)
    print_report(import_result, input_result, args)
    return 0 if import_result["ok"] and input_result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
