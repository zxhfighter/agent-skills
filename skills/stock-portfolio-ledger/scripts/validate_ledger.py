#!/usr/bin/env python3
"""Preflight validation for the stock portfolio ledger skill."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from pathlib import Path


ALLOWED_MARKETS = {"CN", "HK", "US", "FUND"}
REQUIRED_HOLDING_FIELDS = ("证券代码", "证券名称", "持仓数量", "成本价", "market")


def validate_portfolio_file(portfolio_path: str) -> dict:
    errors: list[str] = []
    parsed_path = Path(portfolio_path)

    # 尝试解析相对路径（相对于当前工作目录）
    if not parsed_path.is_absolute():
        # 如果不是绝对路径，也接受，直接检查是否存在
        pass

    if not parsed_path.exists():
        errors.append(f"portfolio 文件不存在: {parsed_path}")
        return {"ok": False, "errors": errors, "summary": {"holding_count": 0}}

    try:
        payload = json.loads(parsed_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"portfolio.json 不是合法 JSON: {exc}")
        return {"ok": False, "errors": errors, "summary": {"holding_count": 0}}

    if not isinstance(payload, dict):
        errors.append("portfolio 顶层结构必须是 JSON object。")
        return {"ok": False, "errors": errors, "summary": {"holding_count": 0}}

    holdings = payload.get("holdings")
    if not isinstance(holdings, list):
        errors.append("字段 `holdings` 必须是数组。")
        return {"ok": False, "errors": errors, "summary": {"holding_count": 0}}

    for index, holding in enumerate(holdings):
        if not isinstance(holding, dict):
            errors.append(f"holdings[{index}] 必须是对象。")
            continue

        for field_name in REQUIRED_HOLDING_FIELDS:
            if field_name not in holding:
                errors.append(f"holdings[{index}] 缺少必填字段 `{field_name}`。")

        market = holding.get("market")
        if market is not None and market not in ALLOWED_MARKETS:
            errors.append(
                f"holdings[{index}] 的 market={market} 不合法，必须属于 {sorted(ALLOWED_MARKETS)}。"
            )

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "summary": {"holding_count": len(holdings)},
    }


def validate_imports() -> dict:
    errors: list[str] = []
    try:
        importlib.import_module("requests")
    except ImportError:
        errors.append("缺少依赖 requests。")

    try:
        importlib.import_module("zoneinfo")
    except ImportError:
        errors.append("缺少依赖 zoneinfo 或 backports.zoneinfo。")

    current_dir = os.path.dirname(os.path.abspath(__file__))

    try:
        importlib.import_module("invest_core.portfolio_ledger")
        importlib.import_module("invest_core.trading_calendar")
    except ImportError as exc:
        errors.append(f"core 模块导入失败: {exc}")

    return {"ok": len(errors) == 0, "errors": errors}


def print_report(import_result: dict, portfolio_result: dict, portfolio_path: str) -> None:
    ok = import_result["ok"] and portfolio_result["ok"]
    status = "PASS" if ok else "FAIL"
    print(f"{status}: stock-portfolio-ledger preflight")
    print(
        json.dumps(
            {
                "ok": ok,
                "portfolio_path": portfolio_path,
                "imports": import_result,
                "portfolio": portfolio_result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 stock-portfolio-ledger 的运行前置条件。")
    parser.add_argument("--portfolio", required=True, help="portfolio.json 的路径（绝对或相对于项目根目录）")
    args = parser.parse_args(argv)

    import_result = validate_imports()
    portfolio_result = validate_portfolio_file(args.portfolio)
    print_report(import_result, portfolio_result, args.portfolio)
    return 0 if import_result["ok"] and portfolio_result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
