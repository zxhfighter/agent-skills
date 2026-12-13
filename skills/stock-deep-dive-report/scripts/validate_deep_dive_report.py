#!/usr/bin/env python3
"""Preflight validation for stock-deep-dive-report."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys


def validate_inputs(config_path: str, output_path: str | None) -> dict:
    errors: list[str] = []

    if not config_path.lower().endswith(".json"):
        errors.append("配置文件必须是 JSON 文件。")

    # 不再强制要求 --output 是绝对路径
    return {"ok": len(errors) == 0, "errors": errors}


def validate_imports() -> dict:
    errors: list[str] = []
    try:
        importlib.import_module("pandas")
    except ImportError as exc:
        errors.append(f"缺少依赖 pandas: {exc}")

    current_dir = os.path.dirname(os.path.abspath(__file__))

    for module_name in ["invest_core.kline_service", "invest_core.data_utils.kline_loader"]:
        try:
            importlib.import_module(module_name)
        except ImportError as exc:
            errors.append(f"{module_name} 导入失败: {exc}")

    return {"ok": len(errors) == 0, "errors": errors}


def validate_config_file(config_path: str) -> dict:
    errors: list[str] = []
    # 不再强制要求 config_path 是绝对路径
    if not os.path.exists(config_path):
        errors.append(f"未找到配置文件: {config_path}")
        return {"ok": False, "errors": errors}

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except Exception as exc:
        errors.append(f"配置文件解析失败: {exc}")
        return {"ok": False, "errors": errors}

    required = ["symbol", "name", "analysis_data"]
    missing = [field for field in required if field not in config]
    if missing:
        errors.append(f"配置缺少必需字段: {missing}")

    return {"ok": len(errors) == 0, "errors": errors}


def print_report(import_result: dict, input_result: dict, config_result: dict, args: argparse.Namespace) -> None:
    ok = import_result["ok"] and input_result["ok"] and config_result["ok"]
    status = "PASS" if ok else "FAIL"
    print(f"{status}: stock-deep-dive-report preflight")
    print(
        json.dumps(
            {
                "ok": ok,
                "inputs": {
                    "config": args.config,
                    "output": args.output,
                },
                "imports": import_result,
                "validation": input_result,
                "config_file": config_result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 stock-deep-dive-report 的运行前置条件。")
    parser.add_argument("--config", required=True, help="配置文件路径（绝对或相对于项目根目录）")
    parser.add_argument("--output", help="输出文件路径（绝对或相对于项目根目录）")
    args = parser.parse_args(argv)

    import_result = validate_imports()
    input_result = validate_inputs(args.config, args.output)
    config_result = validate_config_file(args.config)
    print_report(import_result, input_result, config_result, args)
    return 0 if import_result["ok"] and input_result["ok"] and config_result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
