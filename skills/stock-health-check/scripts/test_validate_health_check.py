from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "validate_health_check.py"


def load_module():
    spec = spec_from_file_location("validate_health_check", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_validate_symbol_accepts_auto_market_defaults():
    module = load_module()

    result = module.validate_inputs(symbol="600519", market="AUTO", period="day", limit=5)

    assert result["ok"] is True
    assert result["errors"] == []


def test_validate_symbol_rejects_empty_symbol():
    module = load_module()

    result = module.validate_inputs(symbol="", market="CN", period="day", limit=5)

    assert result["ok"] is False
    assert any("symbol" in error.lower() for error in result["errors"])


def test_validate_symbol_rejects_non_positive_limit():
    module = load_module()

    result = module.validate_inputs(symbol="600519", market="CN", period="day", limit=0)

    assert result["ok"] is False
    assert any("limit" in error.lower() for error in result["errors"])


def test_main_returns_non_zero_for_invalid_arguments():
    module = load_module()

    exit_code = module.main(["--symbol", "", "--market", "CN", "--period", "day", "--limit", "0"])

    assert exit_code == 1
