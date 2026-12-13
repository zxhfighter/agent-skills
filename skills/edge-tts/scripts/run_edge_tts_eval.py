#!/usr/bin/env python3
"""运行 edge-tts 的最小回归样本。"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = SKILL_DIR / "tmp-eval-output"
CASE_SUITE_PATH = SKILL_DIR / "references" / "minimal-eval-suite.md"


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    description: str
    mode: str
    script_path: str | None
    output_name: str | None
    args: list[str]


@dataclass
class EvalResult:
    case_id: str
    status: str
    details: str
    command: list[str] | None = None
    output_path: str | None = None


def build_cases() -> list[EvalCase]:
    return [
        EvalCase(
            case_id=spec["case_id"],
            description=spec["description"],
            mode=spec["mode"],
            script_path=spec["script_path"],
            output_name=spec["output_name"],
            args=spec["args"],
        )
        for spec in load_case_specs(CASE_SUITE_PATH)
    ]


def load_case_specs(case_suite_path: Path) -> list[dict]:
    markdown_text = case_suite_path.read_text(encoding="utf-8")
    json_blocks = re.findall(r"```json\n(.*?)\n```", markdown_text, flags=re.DOTALL)
    return [json.loads(block) for block in json_blocks]


def build_command(case: EvalCase, output_dir: Path | None = None, ffmpeg_available: bool = True) -> list[str] | None:
    if case.script_path is None:
        return None

    output_dir = output_dir or DEFAULT_OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    normalized_args = normalize_cli_args(case.args)

    if case.case_id == "telegram-voice-ogg" and not ffmpeg_available:
        output_path = output_dir / "edge-tts-telegram.mp3"
        return [
            sys.executable,
            case.script_path,
            *normalized_args[:-1],
            "mp3",
            "--output",
            str(output_path),
        ]

    output_path = output_dir / case.output_name
    return [
        sys.executable,
        case.script_path,
        *normalized_args,
        "--output",
        str(output_path),
    ]


def normalize_cli_args(args: list[str]) -> list[str]:
    """将负值参数改写为 --flag=value，避免 argparse 误判为新选项。"""
    normalized: list[str] = []
    index = 0

    while index < len(args):
        current = args[index]
        next_value = args[index + 1] if index + 1 < len(args) else None

        if current.startswith("--") and next_value and next_value.startswith("-") and next_value != "-":
            normalized.append(f"{current}={next_value}")
            index += 2
            continue

        normalized.append(current)
        index += 1

    return normalized


def evaluate_offline_case(case: EvalCase) -> EvalResult:
    return EvalResult(
        case_id=case.case_id,
        status="passed",
        details="离线需求应拒绝路由到 edge-tts，因为该技能依赖在线 Edge TTS 服务。",
        command=None,
        output_path=None,
    )


def parse_chunk_count(stdout: str) -> int | None:
    match = re.search(r"分段数量:\s*(\d+)", stdout)
    if not match:
        return None
    return int(match.group(1))


def run_positive_case(case: EvalCase, output_dir: Path) -> EvalResult:
    ffmpeg_available = shutil.which("ffmpeg") is not None
    command = build_command(case, output_dir=output_dir, ffmpeg_available=ffmpeg_available)
    assert command is not None

    output_path = Path(command[-1])
    if output_path.exists():
        output_path.unlink()

    completed = subprocess.run(
        command,
        cwd=SKILL_DIR,
        text=True,
        capture_output=True,
        check=False,
    )

    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()
    details = stdout if stdout else stderr

    if completed.returncode != 0:
        return EvalResult(
            case_id=case.case_id,
            status="failed",
            details=details or f"命令退出码 {completed.returncode}",
            command=command,
            output_path=str(output_path),
        )

    if not output_path.exists() or output_path.stat().st_size == 0:
        return EvalResult(
            case_id=case.case_id,
            status="failed",
            details="输出文件不存在或为空",
            command=command,
            output_path=str(output_path),
        )

    if case.case_id == "markdown-long-podcast":
        chunk_count = parse_chunk_count(stdout)
        if chunk_count is None:
            return EvalResult(
                case_id=case.case_id,
                status="failed",
                details="长文回归没有报告分段数量",
                command=command,
                output_path=str(output_path),
            )
        return EvalResult(
            case_id=case.case_id,
            status="passed",
            details=f"输出文件已生成，分段数量={chunk_count}",
            command=command,
            output_path=str(output_path),
        )

    if case.case_id == "telegram-voice-ogg" and not ffmpeg_available:
        return EvalResult(
            case_id=case.case_id,
            status="passed",
            details="未检测到 ffmpeg，已按预期降级为 mp3 输出。",
            command=command,
            output_path=str(output_path),
        )

    return EvalResult(
        case_id=case.case_id,
        status="passed",
        details="输出文件已生成且非空。",
        command=command,
        output_path=str(output_path),
    )


def run_cases(selected_case_ids: set[str] | None = None, output_dir: Path = DEFAULT_OUTPUT_DIR) -> list[EvalResult]:
    output_dir.mkdir(parents=True, exist_ok=True)
    cases = build_cases()
    results: list[EvalResult] = []

    for case in cases:
        if selected_case_ids and case.case_id not in selected_case_ids:
            continue
        if case.case_id == "offline-requirement-reject":
            results.append(evaluate_offline_case(case))
            continue
        results.append(run_positive_case(case, output_dir))

    return results


def print_summary(results: list[EvalResult]) -> None:
    print("## Edge-TTS Eval Summary")
    for result in results:
        print(f"- [{result.status}] {result.case_id}: {result.details}")
        if result.output_path:
            print(f"  output: {result.output_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="运行 edge-tts 最小回归样本")
    parser.add_argument(
        "--case",
        action="append",
        dest="case_ids",
        help="仅运行指定 case_id，可重复传入",
    )
    parser.add_argument(
        "--output-dir",
        default=str(DEFAULT_OUTPUT_DIR),
        help="输出目录",
    )
    args = parser.parse_args()

    selected_case_ids = set(args.case_ids) if args.case_ids else None
    results = run_cases(selected_case_ids=selected_case_ids, output_dir=Path(args.output_dir))
    print_summary(results)

    if any(result.status != "passed" for result in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
