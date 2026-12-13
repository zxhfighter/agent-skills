from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "run_edge_tts_eval.py"
)


def load_module():
    spec = spec_from_file_location("run_edge_tts_eval", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_build_cases_covers_expected_eval_scenarios():
    module = load_module()

    raw_specs = module.load_case_specs(module.CASE_SUITE_PATH)
    cases = module.build_cases()

    assert module.CASE_SUITE_PATH.name == "minimal-eval-suite.md"
    assert [spec["case_id"] for spec in raw_specs] == [
        "text-basic-mp3",
        "markdown-long-podcast",
        "telegram-voice-ogg",
        "offline-requirement-reject",
    ]
    assert [case.case_id for case in cases] == [
        "text-basic-mp3",
        "markdown-long-podcast",
        "telegram-voice-ogg",
        "offline-requirement-reject",
    ]


def test_offline_case_is_rejected_without_running_subprocess():
    module = load_module()
    offline_case = next(
        case for case in module.build_cases() if case.case_id == "offline-requirement-reject"
    )

    result = module.evaluate_offline_case(offline_case)

    assert result.status == "passed"
    assert result.command is None
    assert "离线" in result.details


def test_markdown_case_uses_markdown_script_and_fixture_file():
    module = load_module()
    markdown_case = next(
        case for case in module.build_cases() if case.case_id == "markdown-long-podcast"
    )

    command = module.build_command(markdown_case)

    assert command[:2] == [module.sys.executable, "scripts/markdown_to_podcast.py"]
    assert "references/sample-long-article.md" in command
    assert any(arg == "--rate" or arg.startswith("--rate=") for arg in command)


def test_negative_rate_argument_is_passed_without_argparse_ambiguity():
    module = load_module()
    markdown_case = next(
        case for case in module.build_cases() if case.case_id == "markdown-long-podcast"
    )

    command = module.build_command(markdown_case)

    assert "--rate=-10%" in command
