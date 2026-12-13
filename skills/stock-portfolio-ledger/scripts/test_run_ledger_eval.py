from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "run_ledger_eval.py"


def load_module():
    spec = spec_from_file_location("run_ledger_eval", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_build_cases_contains_unit_and_snapshot_eval_cases():
    module = load_module()

    cases = module.build_cases()

    assert [case.case_id for case in cases] == [
        "unit-ledger",
        "snapshot-ledger",
    ]
    assert cases[0].test_targets == ["test_ledger.py"]
    assert cases[1].test_targets == ["test_ledger_snapshot.py"]


def test_build_pytest_command_uses_uv_run_pytest():
    module = load_module()
    case = module.build_cases()[0]

    command = module.build_pytest_command(case)

    assert command[:3] == ["uv", "run", "pytest"]
    assert command[-1].endswith("test_ledger.py")


def test_print_summary_contains_case_status(capsys):
    module = load_module()
    result = module.EvalResult(
        case_id="unit-ledger",
        status="passed",
        details="all green",
        command=["uv", "run", "pytest"],
    )

    module.print_summary([result])
    captured = capsys.readouterr()

    assert "unit-ledger" in captured.out
    assert "passed" in captured.out
