#!/usr/bin/env python3
"""运行 svg-painter 的最小回归样本。"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from dataclasses import dataclass
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch


SKILL_DIR = Path(__file__).resolve().parent
CASE_SUITE_PATH = SKILL_DIR / "references" / "minimal-eval-suite.md"
SVG_NS = {"svg": "http://www.w3.org/2000/svg"}


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    description: str
    case_type: str
    style: str
    title: str
    width: int
    height: int
    expected_viewbox: str
    expected_text_nodes: list[str]


@dataclass
class EvalResult:
    case_id: str
    status: str
    details: str


def load_case_specs(case_suite_path: Path) -> list[dict]:
    markdown_text = case_suite_path.read_text(encoding="utf-8")
    json_blocks = re.findall(r"```json\n(.*?)\n```", markdown_text, flags=re.DOTALL)
    return [json.loads(block) for block in json_blocks]


def build_cases() -> list[EvalCase]:
    return [
        EvalCase(
            case_id=spec["case_id"],
            description=spec["description"],
            case_type=spec["case_type"],
            style=spec["style"],
            title=spec["title"],
            width=spec["width"],
            height=spec["height"],
            expected_viewbox=spec["expected_viewbox"],
            expected_text_nodes=spec["expected_text_nodes"],
        )
        for spec in load_case_specs(CASE_SUITE_PATH)
    ]


def load_module():
    script_path = SKILL_DIR / "svg_painter.py"
    spec = spec_from_file_location("run_svg_painter_eval_target", script_path)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run_cli(module, argv: list[str]) -> tuple[int, str]:
    stdout = io.StringIO()
    exit_code = 0

    with patch.object(sys, "argv", argv):
        with redirect_stdout(stdout):
            try:
                module.main()
            except SystemExit as exc:
                exit_code = exc.code if isinstance(exc.code, int) else 1

    return exit_code, stdout.getvalue()


def parse_svg(svg_text: str) -> ET.Element:
    return ET.fromstring(svg_text)


def collect_text_nodes(svg_root: ET.Element) -> list[str]:
    return [
        node.text or ""
        for node in svg_root.findall(".//svg:text", SVG_NS)
    ]


def validate_svg_case(svg_text: str, case: EvalCase) -> str | None:
    try:
        svg_root = parse_svg(svg_text)
    except ET.ParseError as exc:
        return f"SVG 无法解析: {exc}"

    if svg_root.tag != "{http://www.w3.org/2000/svg}svg":
        return "根节点不是合法 svg 元素。"

    if svg_root.get("viewBox") != case.expected_viewbox:
        return f"viewBox 不符合预期: expected={case.expected_viewbox}, actual={svg_root.get('viewBox')}"

    text_nodes = collect_text_nodes(svg_root)
    for expected_text in case.expected_text_nodes:
        if expected_text not in text_nodes:
            return f"文本节点缺少预期内容: {expected_text}"

    return None


def evaluate_stdout_case(module, case: EvalCase) -> EvalResult:
    exit_code, stdout = run_cli(
        module,
        [
            "svg_painter.py",
            "--style",
            case.style,
            "--title",
            case.title,
            "--width",
            str(case.width),
            "--height",
            str(case.height),
        ],
    )

    if exit_code != 0:
        return EvalResult(case.case_id, "failed", "stdout 样本不应失败退出。")

    validation_error = validate_svg_case(stdout.strip(), case)
    if validation_error:
        return EvalResult(case.case_id, "failed", validation_error)

    return EvalResult(case.case_id, "passed", "样本按预期输出合法 SVG。")


def evaluate_output_file_case(module, case: EvalCase) -> EvalResult:
    with tempfile.NamedTemporaryFile(suffix=".svg", delete=False) as tmp:
        output_path = Path(tmp.name)

    try:
        exit_code, stdout = run_cli(
            module,
            [
                "svg_painter.py",
                "--style",
                case.style,
                "--title",
                case.title,
                "--width",
                str(case.width),
                "--height",
                str(case.height),
                "--output",
                str(output_path),
            ],
        )

        if exit_code != 0:
            return EvalResult(case.case_id, "failed", "文件输出样本不应失败退出。")

        if "已保存到:" not in stdout:
            return EvalResult(case.case_id, "failed", "CLI 未输出保存提示。")

        if not output_path.exists():
            return EvalResult(case.case_id, "failed", "未生成输出文件。")

        saved_svg = output_path.read_text(encoding="utf-8")
        validation_error = validate_svg_case(saved_svg, case)
        if validation_error:
            return EvalResult(case.case_id, "failed", validation_error)

        return EvalResult(case.case_id, "passed", "输出文件按预期成功保存。")
    finally:
        output_path.unlink(missing_ok=True)


def run_cases(selected_case_ids: set[str] | None = None) -> list[EvalResult]:
    module = load_module()
    results: list[EvalResult] = []

    for case in build_cases():
        if selected_case_ids and case.case_id not in selected_case_ids:
            continue

        if case.case_type == "output_file_positive":
            results.append(evaluate_output_file_case(module, case))
            continue

        results.append(evaluate_stdout_case(module, case))

    return results


def print_summary(results: list[EvalResult]) -> None:
    print("## SVG Painter Eval Summary")
    for result in results:
        print(f"- [{result.status}] {result.case_id}: {result.details}")


def main() -> int:
    parser = argparse.ArgumentParser(description="运行 svg-painter 最小回归样本")
    parser.add_argument(
        "--case",
        action="append",
        dest="case_ids",
        help="仅运行指定 case_id，可重复传入",
    )
    args = parser.parse_args()

    selected_case_ids = set(args.case_ids) if args.case_ids else None
    results = run_cases(selected_case_ids=selected_case_ids)
    print_summary(results)

    if any(result.status != "passed" for result in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
