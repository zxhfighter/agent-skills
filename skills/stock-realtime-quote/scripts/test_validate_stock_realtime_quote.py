from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "validate_stock_realtime_quote.py"


def load_module():
    spec = spec_from_file_location("validate_stock_realtime_quote", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_validate_inputs_accepts_symbols_with_auto_market():
    module = load_module()

    result = module.validate_inputs(
        symbols=["600519", "AAPL"],
        market="AUTO",
        portfolio=None,
    )

    assert result["ok"] is True
    assert result["errors"] == []


def test_validate_inputs_rejects_missing_symbols_and_portfolio():
    module = load_module()

    result = module.validate_inputs(
        symbols=[],
        market="CN",
        portfolio=None,
    )

    assert result["ok"] is False
    assert any("股票代码" in error or "持仓文件" in error for error in result["errors"])


def test_validate_inputs_rejects_invalid_market():
    module = load_module()

    result = module.validate_inputs(
        symbols=["600519"],
        market="EU",
        portfolio=None,
    )

    assert result["ok"] is False
    assert any("market" in error.lower() for error in result["errors"])
