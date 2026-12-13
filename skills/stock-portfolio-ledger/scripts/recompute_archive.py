#!/usr/bin/env python3
"""按「休市守门」口径重算已归档的对账单，覆盖 history/ 下同名 .json / .md。

背景（2026-10 修复）：长假期间 07:00 的盘前 cron 曾把放假前最后一天的 A股/基金旧行情
当成「今日盈亏」天天重放并汇总，污染了归档文件。本脚本按修正后的口径把历史归档重算一遍：
取数日 != summary.date 的市场判定为休市 → 整段从报告剔除、不计入当日合计，
被剔除的原始数据保留在 summary.excluded_markets 里。

口径与 stock-portfolio-ledger 的 `_market_has_session` / `stale_markets` 完全一致；
summary.cum_pnl_cny / realized_pnl_cny 是「全市场累计」口径，与市场展示无关，保持原值。

用法：
    # 重算指定日期（覆盖 history/ 下同名文件）
    uv run python skills/stock-portfolio-ledger/scripts/recompute_archive.py 2026-10-01 2026-10-02

    # 只看会改成什么样，不落盘
    uv run python skills/stock-portfolio-ledger/scripts/recompute_archive.py --dry-run 2026-10-05

    # 指定历史目录 / 批量重算某日期之后的所有归档
    uv run python skills/stock-portfolio-ledger/scripts/recompute_archive.py --history /path/to/history --since 2026-10-01

脚本可重复执行（幂等）：已重算过的文件不会再次变化。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_HISTORY = Path(os.environ.get("INVEST_DATA_DIR", "~/.local/share/agent-skills/invest")).expanduser() / "history"
MARKET_ORDER = ["CN", "HK", "US", "FUND"]
RATE_KEY = {"HK": "HKD_TO_CNY", "US": "USD_TO_CNY"}


def load_ledger_module():
    """从同目录加载 ledger.py（拿到 render_markdown，保证输出格式与生产完全一致）。"""
    spec = importlib.util.spec_from_file_location("ledger_archive", SCRIPT_DIR / "ledger.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 ledger 模块: {SCRIPT_DIR / 'ledger.py'}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def recompute_one(ledger_mod, json_path: Path, dry_run: bool = False) -> str:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    summary = data["summary"]
    rates = summary.get("exchange_rates", {}) or {}
    summary_date = summary["date"]
    market_dates = summary.get("market_dates", {}) or {}

    stale, kept = [], {}
    for code in MARKET_ORDER:
        block = data["markets"].get(code)
        if not block:
            continue
        if market_dates.get(code) and market_dates[code] != summary_date:
            stale.append(code)
        else:
            kept[code] = block

    if not stale:
        return f"{summary_date}: 无需重算（已符合休市守门口径）"

    total = 0.0
    for code, block in kept.items():
        rate = rates.get(RATE_KEY[code], 1.0) if code in RATE_KEY else 1.0
        total += block["pnl"] * rate

    excluded = {
        code: {
            "date": data["markets"][code]["date"],
            "pnl": data["markets"][code]["pnl"],
            "status": data["markets"][code].get("status", ""),
            "holdings": len(data["markets"][code].get("holdings", [])),
        }
        for code in stale
    }

    old_total = summary["total_pnl_cny"]
    data["markets"] = kept
    summary["total_pnl_cny"] = round(total, 2)
    summary["stale_markets"] = stale
    summary["excluded_markets"] = excluded
    # 清掉旧版误用的 --force-market 残留标签
    summary["period"] = summary["period"].replace(" (强行覆盖)", "").replace("(强行覆盖)", "").strip()
    summary["period"] = f"{summary['period']}（已剔除休市市场：{'/'.join(stale)}）"

    if not dry_run:
        json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        md_path = json_path.with_suffix(".md")
        if md_path.exists():
            md_path.write_text(ledger_mod.render_markdown(data), encoding="utf-8")

    tag = "[dry-run] " if dry_run else ""
    return (f"{tag}{summary_date}: 合计 {old_total} → {summary['total_pnl_cny']} 元"
            f"｜剔除 {'/'.join(stale)}｜保留 {'/'.join(kept) or '无'}")


def main() -> int:
    ap = argparse.ArgumentParser(description="按休市守门口径重算已归档对账单")
    ap.add_argument("dates", nargs="*", help="对账日 YYYY-MM-DD（可多个）")
    ap.add_argument("--history", default=str(DEFAULT_HISTORY), help="归档目录")
    ap.add_argument("--since", default=None, help="批量重算该日期（含）之后的所有 ledger-*.json")
    ap.add_argument("--dry-run", action="store_true", help="只打印结果，不写入文件")
    args = ap.parse_args()

    history = Path(os.path.expanduser(args.history))
    if not history.is_dir():
        print(f"❌ 归档目录不存在: {history}", file=sys.stderr)
        return 1

    targets: list[Path] = []
    if args.since:
        targets = sorted(p for p in history.glob("ledger-*.json")
                         if p.stem.replace("ledger-", "") >= args.since)
    targets += [history / f"ledger-{d}.json" for d in args.dates]

    seen, ordered = set(), []
    for p in targets:
        if p not in seen:
            seen.add(p)
            ordered.append(p)
    if not ordered:
        print("❌ 没有指定目标。给日期参数，或用 --since YYYY-MM-DD", file=sys.stderr)
        return 1

    ledger_mod = load_ledger_module()
    failed = 0
    for path in ordered:
        if not path.exists():
            print(f"!! 跳过 {path.name}：文件不存在")
            failed += 1
            continue
        print("✅ " + recompute_one(ledger_mod, path, dry_run=args.dry_run))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
