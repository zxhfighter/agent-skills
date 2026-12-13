from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "run_paddleocr_doc_parsing_eval.py"
)


def load_module():
    spec = spec_from_file_location("run_paddleocr_doc_parsing_eval", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_build_cases_cover_expected_eval_scenarios():
    module = load_module()

    raw_specs = module.load_case_specs(module.CASE_SUITE_PATH)
    cases = module.build_cases()

    assert module.CASE_SUITE_PATH.name == "minimal-eval-suite.md"
    assert [spec["case_id"] for spec in raw_specs] == [
        "local-image-markdown-success",
        "remote-pdf-markdown-success",
        "missing-env-vars-fail-fast",
        "fallback-to-json-when-markdown-missing",
        "local-pdf-markdown-success",
        "remote-download-http-error",
        "api-http-error-fails-cleanly",
        "output-json-file-success",
    ]
    assert [case.case_id for case in cases] == [
        "local-image-markdown-success",
        "remote-pdf-markdown-success",
        "missing-env-vars-fail-fast",
        "fallback-to-json-when-markdown-missing",
        "local-pdf-markdown-success",
        "remote-download-http-error",
        "api-http-error-fails-cleanly",
        "output-json-file-success",
    ]


def test_config_failure_case_fails_fast():
    module = load_module()
    target_module = module.load_module()
    case = next(case for case in module.build_cases() if case.case_id == "missing-env-vars-fail-fast")

    result = module.evaluate_config_failure_case(target_module, case)

    assert result.status == "passed"
    assert "快速失败" in result.details


def test_remote_pdf_case_runs_successfully():
    module = load_module()
    target_module = module.load_module()
    case = next(case for case in module.build_cases() if case.case_id == "remote-pdf-markdown-success")

    result = module.evaluate_parse_case(target_module, case)

    assert result.status == "passed"
    assert "预期输出" in result.details or "按预期输出" in result.details


def test_json_fallback_case_runs_successfully():
    module = load_module()
    target_module = module.load_module()
    case = next(
        case for case in module.build_cases() if case.case_id == "fallback-to-json-when-markdown-missing"
    )

    result = module.evaluate_parse_case(target_module, case)

    assert result.status == "passed"
    assert "预期输出" in result.details or "按预期输出" in result.details


def test_download_failure_case_reports_expected_error():
    module = load_module()
    target_module = module.load_module()
    case = next(case for case in module.build_cases() if case.case_id == "remote-download-http-error")

    result = module.evaluate_parse_case(target_module, case)

    assert result.status == "passed"
    assert "下载失败" in result.details


def test_api_failure_case_reports_response_body():
    module = load_module()
    target_module = module.load_module()
    case = next(case for case in module.build_cases() if case.case_id == "api-http-error-fails-cleanly")

    result = module.evaluate_parse_case(target_module, case)

    assert result.status == "passed"
    assert "响应体" in result.details


def test_output_file_case_saves_json_successfully():
    module = load_module()
    target_module = module.load_module()
    case = next(case for case in module.build_cases() if case.case_id == "output-json-file-success")

    result = module.evaluate_parse_case(target_module, case)

    assert result.status == "passed"
    assert "输出文件" in result.details
