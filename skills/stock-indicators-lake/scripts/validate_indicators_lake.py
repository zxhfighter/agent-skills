#!/usr/bin/env python3
"""Preflight validation for stock-indicators-lake."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys


ALLOWED_SOURCES = {"api", "file", "stdin"}
ALLOWED_PERIODS = {"day", "week", "month"}


def validate_inputs(symbol: str | None, source: str, period: str, limit: int, data_file: str | None) -> dict:
    errors: list[str] = []

    if source not in ALLOWED_SOURCES:
        errors.append(f"source={source} 不合法，必须属于 {sorted(ALLOWED_SOURCES)}。")

    if period not in ALLOWED_PERIODS:
        errors.append(f"period={period} 不合法，必须属于 {sorted(ALLOWED_PERIODS)}。")

    if limit <= 0:
        errors.append("limit 必须大于 0。")

    if source == "api" and (symbol is None or not str(symbol).strip()):
        errors.append("source=api 时必须提供 symbol。")

    if source == "file" and (data_file is None or not str(data_file).strip()):
        errors.append("source=file 时必须提供 --data-file。")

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
        importlib.import_module("invest_core.data_utils.kline_loader")
    except ImportError as exc:
        errors.append(f"core 模块导入失败: {exc}")

    return {"ok": len(errors) == 0, "errors": errors}


def print_report(import_result: dict, input_result: dict, args: argparse.Namespace) -> None:
    ok = import_result["ok"] and input_result["ok"]
    status = "PASS" if ok else "FAIL"
    print(f"{status}: stock-indicators-lake preflight")
    print(
        json.dumps(
            {
                "ok": ok,
                "inputs": {
                    "symbol": args.symbol,
                    "source": args.source,
                    "period": args.period,
                    "limit": args.limit,
                    "data_file": args.data_file,
                },
                "imports": import_result,
                "validation": input_result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 stock-indicators-lake 的运行前置条件。")
    parser.add_argument("--symbol", help="股票代码，source=api 时必填")
    parser.add_argument("--source", default="api", help="数据来源: api/file/stdin")
    parser.add_argument("--period", default="day", help="K线周期: day/week/month")
    parser.add_argument("--limit", type=int, default=100, help="历史样本数")
    parser.add_argument("--data-file", help="source=file 时使用的本地 JSON 文件")
    args = parser.parse_args(argv)

    import_result = validate_imports()
    input_result = validate_inputs(args.symbol, args.source, args.period, args.limit, args.data_file)
    print_report(import_result, input_result, args)
    return 0 if import_result["ok"] and input_result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
