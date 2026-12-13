#!/usr/bin/env python3
"""Preflight validation for stock-kline-echarts."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys


def validate_inputs(
    symbol: str | None,
    source: str,
    data_file: str | None,
    output: str,
    market: str,
    period: str,
    limit: int,
) -> dict:
    errors: list[str] = []

    if source not in {"api", "file", "stdin"}:
        errors.append(f"source 不合法: {source}")
    if market not in {"CN", "HK", "US", "AUTO"}:
        errors.append(f"market 不合法: {market}")
    if period not in {"day", "week", "month"}:
        errors.append(f"period 不合法: {period}")
    if limit <= 0:
        errors.append("limit 必须大于 0。")
    if not output or not str(output).strip():
        errors.append("output 不能为空。")
    if source == "api" and (not symbol or not str(symbol).strip()):
        errors.append("source=api 时必须提供 symbol。")
    if source == "file" and (not data_file or not str(data_file).strip()):
        errors.append("source=file 时必须提供 --data-file。")

    return {"ok": len(errors) == 0, "errors": errors}


def validate_imports() -> dict:
    errors: list[str] = []
    for module_name in ["pandas"]:
        try:
            importlib.import_module(module_name)
        except ImportError as exc:
            errors.append(f"{module_name} 导入失败: {exc}")

    current_dir = os.path.dirname(os.path.abspath(__file__))

    for module_name in [
        "invest_core.kline_service",
        "invest_core.kline_chart_service",
        "invest_core.data_utils.kline_loader",
    ]:
        try:
            importlib.import_module(module_name)
        except ImportError as exc:
            errors.append(f"{module_name} 导入失败: {exc}")

    return {"ok": len(errors) == 0, "errors": errors}


def print_report(import_result: dict, input_result: dict, args: argparse.Namespace) -> None:
    ok = import_result["ok"] and input_result["ok"]
    status = "PASS" if ok else "FAIL"
    print(f"{status}: stock-kline-echarts preflight")
    print(
        json.dumps(
            {
                "ok": ok,
                "inputs": {
                    "symbol": args.symbol,
                    "source": args.source,
                    "data_file": args.data_file,
                    "output": args.output,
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
    parser = argparse.ArgumentParser(description="校验 stock-kline-echarts 的运行前置条件。")
    parser.add_argument("--symbol", help="股票代码，source=api 时必填")
    parser.add_argument("--market", default="AUTO", choices=["CN", "HK", "US", "AUTO"])
    parser.add_argument("--period", default="day", choices=["day", "week", "month"])
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--output", default="kline.html")
    parser.add_argument("--source", default="api", choices=["api", "file", "stdin"])
    parser.add_argument("--data-file")
    args = parser.parse_args(argv)

    import_result = validate_imports()
    input_result = validate_inputs(
        symbol=args.symbol,
        source=args.source,
        data_file=args.data_file,
        output=args.output,
        market=args.market,
        period=args.period,
        limit=args.limit,
    )
    print_report(import_result, input_result, args)
    return 0 if import_result["ok"] and input_result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
