#!/usr/bin/env python3

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


DEFAULT_CODES = [
    "600519",
    "300750",
    "601318",
]


def build_command(code: str, market: str = "CN") -> list[str]:
    return [
        sys.executable,
        "scripts/fetch_all.py",
        code,
        "--market",
        market,
    ]


def run_batch(codes: list[str], market: str = "CN") -> None:
    skill_dir = Path(__file__).resolve().parent
    for code in codes:
        print(f"\n{'=' * 60}")
        print(f"Fetching {code}...")
        print("=" * 60)
        subprocess.run(build_command(code, market=market), cwd=skill_dir, check=True)


def main() -> int:
    run_batch(DEFAULT_CODES, market="CN")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
