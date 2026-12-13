#!/usr/bin/env python3
"""运行 paddleocr-doc-parsing 的最小回归样本。"""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import io
import json
import re
import requests
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import MagicMock, patch


SKILL_DIR = Path(__file__).resolve().parents[1]
CASE_SUITE_PATH = SKILL_DIR / "references" / "minimal-eval-suite.md"


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    description: str
    case_type: str
    input_source: str
    input_type: str
    mock_mode: str | None = None
    expected_output_contains: list[str] | None = None
    expected_error_contains: str | None = None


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
            input_source=spec["input_source"],
            input_type=spec["input_type"],
            mock_mode=spec.get("mock_mode"),
            expected_output_contains=spec.get("expected_output_contains"),
            expected_error_contains=spec.get("expected_error_contains"),
        )
        for spec in load_case_specs(CASE_SUITE_PATH)
    ]


def load_module():
    script_path = SKILL_DIR / "scripts" / "paddleocr_parse.py"
    spec = spec_from_file_location("run_paddleocr_doc_parsing_target", script_path)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def build_mock_api_result(mock_mode: str | None) -> dict:
    if mock_mode == "markdown_success":
        return {
            "result": {
                "layoutParsingResults": [
                    {"markdown": {"text": "# OCR Result\n\nInvoice Total"}},
                ]
            }
        }
    if mock_mode == "json_fallback":
        return {
            "result": {
                "layoutParsingResults": [
                    {"plainText": "Detected fallback text"},
                ]
            }
        }
    raise ValueError(f"Unknown mock mode: {mock_mode}")


def build_http_error(message: str, response_text: str = "") -> requests.exceptions.HTTPError:
    response = MagicMock()
    response.text = response_text
    return requests.exceptions.HTTPError(message, response=response)


def prepare_local_input(case: EvalCase) -> str:
    suffix = ".pdf" if case.input_type == "pdf" else ".png"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(b"fake binary content")
        return tmp.name


def execute_main(module, argv: list[str], env: dict[str, str], patches_to_apply: list):
    stdout = io.StringIO()
    stderr = io.StringIO()
    exit_code = 0

    with patch.dict(module.os.environ, env, clear=True), patch.object(module.sys, "argv", argv):
        with redirect_stdout(stdout), redirect_stderr(stderr):
            with ExitStack() as stack:
                for patcher in patches_to_apply:
                    stack.enter_context(patcher)
                try:
                    module.main()
                except SystemExit as exc:
                    exit_code = exc.code if isinstance(exc.code, int) else 1

    return exit_code, stdout.getvalue(), stderr.getvalue()


def evaluate_parse_case(module, case: EvalCase) -> EvalResult:
    env = {
        "PADDLEOCR_API_URL": "https://example.com/layout-parsing",
        "PADDLEOCR_ACCESS_TOKEN": "test-token",
    }

    output_path = None
    if case.input_source.startswith("http"):
        input_value = case.input_source
        mock_get = patch.object(module.requests, "get")
        mocked_get = mock_get.start()
        if case.mock_mode == "download_http_error":
            mocked_get.side_effect = build_http_error("404 Client Error", "download failed")
        else:
            mocked_response = MagicMock()
            mocked_response.content = b"remote file content"
            mocked_get.return_value = mocked_response
    else:
        input_value = prepare_local_input(case)
        mock_get = patch.object(module.requests, "get")
        mocked_get = mock_get.start()

    mock_session = MagicMock()
    if case.mock_mode == "api_http_error":
        mock_session.post.side_effect = build_http_error("500 Server Error", "upstream failure")
    elif case.mock_mode != "download_http_error":
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = build_mock_api_result(case.mock_mode)
        mock_session.post.return_value = mock_response

    argv = ["paddleocr_parse.py", input_value]
    if case.input_type == "pdf":
        argv.extend(["-t", "pdf"])
    if case.case_type == "output_file_positive":
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            output_path = tmp.name
        argv.extend(["-o", output_path])

    try:
        exit_code, stdout, stderr = execute_main(
            module,
            argv,
            env,
            [
                patch.object(module, "build_retry_session", return_value=mock_session),
                patch.object(module.logger, "warning"),
            ],
        )
    finally:
        mock_get.stop()
        if not case.input_source.startswith("http"):
            Path(input_value).unlink(missing_ok=True)

    combined = stdout + stderr

    if case.case_type in {"parse_positive", "output_file_positive", "fallback_positive"} and exit_code != 0:
        return EvalResult(case.case_id, "failed", f"样本不应失败: {combined}")

    if case.case_type == "parse_positive":
        for fragment in case.expected_output_contains or []:
            if fragment not in combined:
                return EvalResult(case.case_id, "failed", f"输出缺少预期片段: {fragment}")

        if case.input_source.startswith("http") and not mocked_get.called:
            return EvalResult(case.case_id, "failed", "远程 URL 样本应先执行下载。")

        return EvalResult(case.case_id, "passed", "样本按预期输出结果。")

    if case.case_type == "fallback_positive":
        for fragment in case.expected_output_contains or []:
            if fragment not in combined:
                return EvalResult(case.case_id, "failed", f"回退 JSON 缺少预期片段: {fragment}")
        return EvalResult(case.case_id, "passed", "样本按预期输出结果。")

    if case.case_type == "output_file_positive":
        for fragment in case.expected_output_contains or []:
            if fragment not in combined:
                if output_path:
                    Path(output_path).unlink(missing_ok=True)
                return EvalResult(case.case_id, "failed", f"输出提示缺少预期片段: {fragment}")
        if not output_path or not Path(output_path).exists():
            return EvalResult(case.case_id, "failed", "输出文件未生成。")
        saved_payload = json.loads(Path(output_path).read_text(encoding="utf-8"))
        Path(output_path).unlink(missing_ok=True)
        if "result" not in saved_payload:
            return EvalResult(case.case_id, "failed", "输出文件中缺少完整 JSON 结果。")
        return EvalResult(case.case_id, "passed", "输出文件按预期成功保存。")

    if case.case_type == "download_failure":
        if exit_code == 0:
            return EvalResult(case.case_id, "failed", "下载失败例应失败退出。")
        if case.expected_error_contains and case.expected_error_contains not in combined:
            return EvalResult(case.case_id, "failed", "下载失败错误信息未包含预期片段。")
        if mock_session.post.called:
            return EvalResult(case.case_id, "failed", "下载失败后不应继续调用 PaddleOCR API。")
        return EvalResult(case.case_id, "passed", "下载失败例按预期返回错误。")

    if case.case_type == "api_failure":
        if exit_code == 0:
            return EvalResult(case.case_id, "failed", "API 失败例应失败退出。")
        if case.expected_error_contains and case.expected_error_contains not in combined:
            return EvalResult(case.case_id, "failed", "API 失败错误信息未包含预期片段。")
        if "Response body: upstream failure" not in combined:
            return EvalResult(case.case_id, "failed", "API 失败时未输出响应体。")
        return EvalResult(case.case_id, "passed", "API 失败例按预期返回错误与响应体。")

    return EvalResult(case.case_id, "failed", f"未知 case_type: {case.case_type}")


def evaluate_config_failure_case(module, case: EvalCase) -> EvalResult:
    input_value = prepare_local_input(case)
    mock_logger_error = MagicMock()
    try:
        exit_code, _stdout, _stderr = execute_main(
            module,
            ["paddleocr_parse.py", input_value],
            {},
            [
                patch.object(module, "build_retry_session"),
                patch.object(module.logger, "error", mock_logger_error),
            ],
        )
    finally:
        Path(input_value).unlink(missing_ok=True)

    if exit_code == 0:
        return EvalResult(case.case_id, "failed", "缺少环境变量时应失败退出。")

    if case.expected_error_contains and not any(
        case.expected_error_contains in str(call.args[0]) for call in mock_logger_error.call_args_list
    ):
        return EvalResult(case.case_id, "failed", "错误信息未包含预期环境变量提示。")

    return EvalResult(case.case_id, "passed", "缺少环境变量时按预期快速失败。")


def run_cases(selected_case_ids: set[str] | None = None) -> list[EvalResult]:
    module = load_module()
    results: list[EvalResult] = []

    for case in build_cases():
        if selected_case_ids and case.case_id not in selected_case_ids:
            continue

        if case.case_type == "config_failure":
            results.append(evaluate_config_failure_case(module, case))
            continue

        results.append(evaluate_parse_case(module, case))

    return results


def print_summary(results: list[EvalResult]) -> None:
    print("## PaddleOCR Doc Parsing Eval Summary")
    for result in results:
        print(f"- [{result.status}] {result.case_id}: {result.details}")


def main() -> int:
    parser = argparse.ArgumentParser(description="运行 paddleocr-doc-parsing 最小回归样本")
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
