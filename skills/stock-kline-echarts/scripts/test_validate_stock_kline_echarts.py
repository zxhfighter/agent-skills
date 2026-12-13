from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "validate_stock_kline_echarts.py"


def load_module():
    spec = spec_from_file_location("validate_stock_kline_echarts", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_validate_inputs_accepts_api_source_with_symbol():
    module = load_module()

    result = module.validate_inputs(
        symbol="600519",
        source="api",
        data_file=None,
        output="kline.html",
        market="AUTO",
        period="day",
        limit=100,
    )

    assert result["ok"] is True
    assert result["errors"] == []


def test_validate_inputs_rejects_file_source_without_data_file():
    module = load_module()

    result = module.validate_inputs(
        symbol="600519",
        source="file",
        data_file=None,
        output="kline.html",
        market="AUTO",
        period="day",
        limit=100,
    )

    assert result["ok"] is False
    assert any("data-file" in error for error in result["errors"])


def test_validate_inputs_rejects_non_positive_limit():
    module = load_module()

    result = module.validate_inputs(
        symbol="600519",
        source="api",
        data_file=None,
        output="kline.html",
        market="AUTO",
        period="day",
        limit=0,
    )

    assert result["ok"] is False
    assert any("limit" in error.lower() for error in result["errors"])
