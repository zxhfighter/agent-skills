from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "run_stock_realtime_quote_eval.py"


def load_module():
    spec = spec_from_file_location("run_stock_realtime_quote_eval", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_build_cases_contains_unit_fetch_prices_case():
    module = load_module()

    cases = module.build_cases()

    assert [case.case_id for case in cases] == ["unit-fetch-prices"]
    assert cases[0].test_targets == ["test_fetch_prices.py"]


def test_build_pytest_command_uses_uv_run_pytest():
    module = load_module()

    command = module.build_pytest_command(module.build_cases()[0])

    assert command[:3] == ["uv", "run", "pytest"]
    assert command[-1].endswith("test_fetch_prices.py")
