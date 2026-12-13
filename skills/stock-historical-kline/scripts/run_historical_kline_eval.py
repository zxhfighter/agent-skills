#!/usr/bin/env python3
"""Run the minimal regression suite for stock-historical-kline."""

from __future__ import annotations

import argparse
import subprocess
from dataclasses import dataclass
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    description: str
    test_targets: list[str]


def build_cases() -> list[EvalCase]:
    return [
        EvalCase(
            case_id="unit-fetch-kline",
            description="fetch_kline 单元测试",
            test_targets=["test_fetch_kline.py"],
        ),
        EvalCase(
            case_id="unit-validate-historical-kline",
            description="validate_historical_kline 单元测试",
            test_targets=["test_validate_historical_kline.py"],
        ),
        EvalCase(
            case_id="unit-run-historical-kline-eval",
            description="run_historical_kline_eval 单元测试",
            test_targets=["test_run_historical_kline_eval.py"],
        )
    ]


def build_pytest_command(case: EvalCase) -> list[str]:
    return [
        "uv",
        "run",
        "pytest",
        *[str(SCRIPT_DIR / target) for target in case.test_targets],
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="运行 stock-historical-kline 最小回归样本")
    parser.add_argument("--case", action="append", dest="case_ids", help="仅运行指定 case_id，可重复传入")
    args = parser.parse_args(argv)

    selected_case_ids = set(args.case_ids) if args.case_ids else None
    results: list[tuple[str, int, str]] = []
    for case in build_cases():
        if selected_case_ids and case.case_id not in selected_case_ids:
            continue
        command = build_pytest_command(case)
        completed = subprocess.run(
            command,
            cwd=SCRIPT_DIR.parent.parent.parent.parent,
            text=True,
            capture_output=True,
            check=False,
        )
        output = completed.stdout.strip() or completed.stderr.strip() or f"exit={completed.returncode}"
        summary_line = output.splitlines()[-1] if output else f"exit={completed.returncode}"
        results.append((case.case_id, completed.returncode, summary_line))

    print("## stock-historical-kline Eval Summary")
    for case_id, return_code, summary_line in results:
        status = "passed" if return_code == 0 else "failed"
        print(f"- [{status}] {case_id}: {summary_line}")

    return 0 if all(return_code == 0 for _, return_code, _ in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
