#!/usr/bin/env python3
"""Preflight validation for stock-daily-review."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys


def validate_inputs(portfolio: str | None, file_path: str | None, tech_top_n: int) -> dict:
    errors: list[str] = []

    if portfolio and file_path:
        errors.append("--portfolio 与 --file 不能同时提供。")

    if tech_top_n <= 0:
        errors.append("--tech-top-n 必须大于 0。")

    return {"ok": len(errors) == 0, "errors": errors}


def validate_imports() -> dict:
    errors: list[str] = []
    try:
        importlib.import_module("pandas")
        importlib.import_module("requests")
    except ImportError as exc:
        errors.append(f"缺少依赖: {exc}")

    current_dir = os.path.dirname(os.path.abspath(__file__))

    for module_name in ["invest_core.indicator_pipeline", "invest_core.portfolio_ledger", "invest_core.sector_service"]:
        try:
            importlib.import_module(module_name)
        except ImportError as exc:
            errors.append(f"{module_name} 导入失败: {exc}")

    return {"ok": len(errors) == 0, "errors": errors}


def validate_portfolio_file(file_path: str | None) -> dict:
    errors: list[str] = []
    if file_path:
        expanded = os.path.expanduser(file_path)
        if not os.path.exists(expanded):
            errors.append(f"未找到持仓文件: {expanded}")
        # 不再强制要求 --file 是绝对路径
    return {"ok": len(errors) == 0, "errors": errors}


def print_report(import_result: dict, input_result: dict, file_result: dict, args: argparse.Namespace) -> None:
    ok = import_result["ok"] and input_result["ok"] and file_result["ok"]
    status = "PASS" if ok else "FAIL"
    print(f"{status}: stock-daily-review preflight")
    print(
        json.dumps(
            {
                "ok": ok,
                "inputs": {
                    "portfolio": args.portfolio,
                    "file": args.file,
                    "tech_top_n": args.tech_top_n,
                },
                "imports": import_result,
                "validation": input_result,
                "portfolio_file": file_result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 stock-daily-review 的运行前置条件。")
    parser.add_argument("--portfolio", help="持仓 JSON 字符串，或持仓 JSON 文件路径")
    parser.add_argument("--file", help="指定持仓 JSON 文件路径")
    parser.add_argument("--tech-top-n", type=int, default=5, help="技术面异动展示条数")
    args = parser.parse_args(argv)

    import_result = validate_imports()
    input_result = validate_inputs(args.portfolio, args.file, args.tech_top_n)
    file_result = validate_portfolio_file(args.file)
    print_report(import_result, input_result, file_result, args)
    return 0 if import_result["ok"] and input_result["ok"] and file_result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
