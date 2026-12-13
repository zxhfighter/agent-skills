from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "run_pinme_deploy_eval.py"
)


def load_module():
    spec = spec_from_file_location("run_pinme_deploy_eval", SCRIPT_PATH)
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
        "ready-dist-preview-url",
        "build-before-upload-preview-url",
        "ssr-app-route-negative",
        "no-static-output-fails-cleanly",
    ]
    assert [case.case_id for case in cases] == [
        "ready-dist-preview-url",
        "build-before-upload-preview-url",
        "ssr-app-route-negative",
        "no-static-output-fails-cleanly",
    ]


def test_route_negative_case_skips_deployment_execution():
    module = load_module()
    negative_case = next(
        case for case in module.build_cases() if case.case_id == "ssr-app-route-negative"
    )

    result = module.evaluate_route_negative_case(negative_case)

    assert result.status == "passed"
    assert result.preview_url is None
    assert "SSR" in result.details


def test_ready_dist_case_does_not_attempt_build_and_returns_preview_url():
    module = load_module()
    ready_case = next(
        case for case in module.build_cases() if case.case_id == "ready-dist-preview-url"
    )

    result = module.run_execution_case(ready_case)

    assert result.status == "passed"
    assert result.preview_url == ready_case.expected_preview_url
    assert "预览链接" in result.details


def test_build_case_attempts_build_before_returning_preview_url():
    module = load_module()
    build_case = next(
        case
        for case in module.build_cases()
        if case.case_id == "build-before-upload-preview-url"
    )

    result = module.run_execution_case(build_case)

    assert result.status == "passed"
    assert result.preview_url == build_case.expected_preview_url
    assert "先构建" in result.details


def test_failure_case_stops_before_upload_and_reports_missing_static_output():
    module = load_module()
    failure_case = next(
        case
        for case in module.build_cases()
        if case.case_id == "no-static-output-fails-cleanly"
    )

    result = module.run_execution_case(failure_case)

    assert result.status == "passed"
    assert result.preview_url is None
    assert "静态目录" in result.details
