#!/usr/bin/env python3
"""Run the minimal regression suite for stock-portfolio-ledger."""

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


@dataclass
class EvalResult:
    case_id: str
    status: str
    details: str
    command: list[str]


def build_cases() -> list[EvalCase]:
    return [
        EvalCase(
            case_id="unit-ledger",
            description="账本核心单元测试",
            test_targets=["test_ledger.py"],
        ),
        EvalCase(
            case_id="snapshot-ledger",
            description="跨时段快照回放测试",
            test_targets=["test_ledger_snapshot.py"],
        ),
    ]


def build_pytest_command(case: EvalCase) -> list[str]:
    return [
        "uv",
        "run",
        "pytest",
        *[str(SCRIPT_DIR / target) for target in case.test_targets],
    ]


def run_case(case: EvalCase) -> EvalResult:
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
    return EvalResult(
        case_id=case.case_id,
        status="passed" if completed.returncode == 0 else "failed",
        details=summary_line,
        command=command,
    )


def print_summary(results: list[EvalResult]) -> None:
    print("## stock-portfolio-ledger Eval Summary")
    for result in results:
        print(f"- [{result.status}] {result.case_id}: {result.details}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="运行 stock-portfolio-ledger 最小回归样本")
    parser.add_argument(
        "--case",
        action="append",
        dest="case_ids",
        help="仅运行指定 case_id，可重复传入",
    )
    args = parser.parse_args(argv)

    selected_case_ids = set(args.case_ids) if args.case_ids else None
    cases = build_cases()
    results = []
    for case in cases:
        if selected_case_ids and case.case_id not in selected_case_ids:
            continue
        results.append(run_case(case))

    print_summary(results)
    if any(result.status != "passed" for result in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
