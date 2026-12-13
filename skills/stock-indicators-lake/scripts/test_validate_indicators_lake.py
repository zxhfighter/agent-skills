from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "validate_indicators_lake.py"


def load_module():
    spec = spec_from_file_location("validate_indicators_lake", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_validate_inputs_accepts_api_mode_with_symbol():
    module = load_module()

    result = module.validate_inputs(symbol="600519", source="api", period="day", limit=100, data_file=None)

    assert result["ok"] is True
    assert result["errors"] == []


def test_validate_inputs_rejects_api_mode_without_symbol():
    module = load_module()

    result = module.validate_inputs(symbol=None, source="api", period="day", limit=100, data_file=None)

    assert result["ok"] is False
    assert any("symbol" in error.lower() for error in result["errors"])


def test_validate_inputs_rejects_file_mode_without_data_file():
    module = load_module()

    result = module.validate_inputs(symbol=None, source="file", period="day", limit=100, data_file=None)

    assert result["ok"] is False
    assert any("data-file" in error.lower() for error in result["errors"])
