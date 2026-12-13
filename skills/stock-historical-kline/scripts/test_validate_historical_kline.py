from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "validate_historical_kline.py"


def load_module():
    spec = spec_from_file_location("validate_historical_kline", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_validate_inputs_accepts_basic_cli_arguments():
    module = load_module()

    result = module.validate_inputs(
        symbol="600519",
        market="AUTO",
        period="day",
        limit=30,
        output="text",
        cache_ttl=None,
    )

    assert result["ok"] is True
    assert result["errors"] == []


def test_validate_inputs_rejects_non_positive_limit():
    module = load_module()

    result = module.validate_inputs(
        symbol="600519",
        market="AUTO",
        period="day",
        limit=0,
        output="text",
        cache_ttl=None,
    )

    assert result["ok"] is False
    assert any("limit" in error.lower() for error in result["errors"])


def test_validate_inputs_rejects_negative_cache_ttl():
    module = load_module()

    result = module.validate_inputs(
        symbol="600519",
        market="AUTO",
        period="day",
        limit=30,
        output="json",
        cache_ttl=-1,
    )

    assert result["ok"] is False
    assert any("cache_ttl" in error for error in result["errors"])
