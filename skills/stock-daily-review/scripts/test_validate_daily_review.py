from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "validate_daily_review.py"


def load_module():
    spec = spec_from_file_location("validate_daily_review", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_validate_inputs_accepts_default_run():
    module = load_module()

    result = module.validate_inputs(portfolio=None, file_path=None, tech_top_n=5)

    assert result["ok"] is True
    assert result["errors"] == []


def test_validate_inputs_rejects_non_positive_tech_top_n():
    module = load_module()

    result = module.validate_inputs(portfolio=None, file_path=None, tech_top_n=0)

    assert result["ok"] is False
    assert any("tech-top-n" in error.lower() for error in result["errors"])


def test_validate_inputs_rejects_both_portfolio_and_file():
    module = load_module()

    result = module.validate_inputs(portfolio="[]", file_path="/tmp/portfolio.json", tech_top_n=5)

    assert result["ok"] is False
    assert any("portfolio" in error.lower() and "file" in error.lower() for error in result["errors"])
