#!/usr/bin/env python3
"""Preflight validation for stock-realtime-quote."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys


def validate_inputs(symbols: list[str], market: str, portfolio: str | None) -> dict:
    errors: list[str] = []

    if market not in {"CN", "HK", "US", "FUND", "AUTO"}:
        errors.append(f"market 不合法: {market}")
    if not symbols and not portfolio:
        errors.append("必须提供股票代码或持仓文件。")
    if portfolio is not None and not str(portfolio).strip():
        errors.append("portfolio 不能为空字符串。")

    return {"ok": len(errors) == 0, "errors": errors}


def validate_imports() -> dict:
    errors: list[str] = []
    for module_name in ["pandas", "requests"]:
        try:
            importlib.import_module(module_name)
        except ImportError as exc:
            errors.append(f"{module_name} 导入失败: {exc}")

    current_dir = os.path.dirname(os.path.abspath(__file__))

    for module_name in [
        "invest_core.portfolio_ledger",
        "invest_core.data_fetcher.tencent_quote",
        "invest_core.data_fetcher.tencent_fund",
        "invest_core.data_utils.symbol",
    ]:
        try:
            importlib.import_module(module_name)
        except ImportError as exc:
            errors.append(f"{module_name} 导入失败: {exc}")

    return {"ok": len(errors) == 0, "errors": errors}


def print_report(import_result: dict, input_result: dict, args: argparse.Namespace) -> None:
    ok = import_result["ok"] and input_result["ok"]
    status = "PASS" if ok else "FAIL"
    print(f"{status}: stock-realtime-quote preflight")
    print(
        json.dumps(
            {
                "ok": ok,
                "inputs": {
                    "symbols": args.symbols,
                    "market": args.market,
                    "portfolio": args.portfolio,
                },
                "imports": import_result,
                "validation": input_result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 stock-realtime-quote 的运行前置条件。")
    parser.add_argument("symbols", nargs="*", help="股票代码列表")
    parser.add_argument("--market", default="CN", choices=["CN", "HK", "US", "FUND", "AUTO"])
    parser.add_argument("--portfolio", help="持仓文件路径")
    args = parser.parse_args(argv)

    import_result = validate_imports()
    input_result = validate_inputs(
        symbols=args.symbols,
        market=args.market,
        portfolio=args.portfolio,
    )
    print_report(import_result, input_result, args)
    return 0 if import_result["ok"] and input_result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
