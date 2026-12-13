from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "run_svg_painter_eval.py"


def load_module():
    spec = spec_from_file_location("run_svg_painter_eval", SCRIPT_PATH)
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
        "escaped-special-title",
        "custom-viewbox-size",
        "small-canvas-valid-svg",
        "output-file-success",
    ]
    assert [case.case_id for case in cases] == [
        "escaped-special-title",
        "custom-viewbox-size",
        "small-canvas-valid-svg",
        "output-file-success",
    ]


def test_special_title_case_runs_successfully():
    module = load_module()
    target_module = module.load_module()
    case = next(case for case in module.build_cases() if case.case_id == "escaped-special-title")

    result = module.evaluate_stdout_case(target_module, case)

    assert result.status == "passed"
    assert "合法 SVG" in result.details


def test_small_canvas_case_runs_successfully():
    module = load_module()
    target_module = module.load_module()
    case = next(case for case in module.build_cases() if case.case_id == "small-canvas-valid-svg")

    result = module.evaluate_stdout_case(target_module, case)

    assert result.status == "passed"
    assert "合法 SVG" in result.details


def test_output_file_case_saves_svg_successfully():
    module = load_module()
    target_module = module.load_module()
    case = next(case for case in module.build_cases() if case.case_id == "output-file-success")

    result = module.evaluate_output_file_case(target_module, case)

    assert result.status == "passed"
    assert "成功保存" in result.details
