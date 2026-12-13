from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "validate_ledger.py"


def load_module():
    spec = spec_from_file_location("validate_ledger", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_validate_portfolio_accepts_existing_absolute_path(tmp_path):
    module = load_module()
    portfolio_path = tmp_path / "portfolio.json"
    portfolio_path.write_text(
        json.dumps(
            {
                "holdings": [
                    {
                        "证券代码": "600001",
                        "证券名称": "测试股票",
                        "持仓数量": 100,
                        "成本价": 8.0,
                        "market": "CN",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    result = module.validate_portfolio_file(str(portfolio_path))

    assert result["ok"] is True
    assert result["summary"]["holding_count"] == 1
    assert result["errors"] == []


def test_validate_portfolio_accepts_relative_path(tmp_path):
    module = load_module()
    portfolio_path = tmp_path / "portfolio.json"
    portfolio_path.write_text('{"holdings": []}', encoding="utf-8")
    
    # 切换到临时目录进行测试
    import os
    original_cwd = os.getcwd()
    os.chdir(str(tmp_path))
    
    try:
        result = module.validate_portfolio_file("portfolio.json")
        assert result["ok"] is True
        assert result["errors"] == []
    finally:
        os.chdir(original_cwd)


def test_validate_portfolio_rejects_missing_required_fields(tmp_path):
    module = load_module()
    portfolio_path = tmp_path / "portfolio.json"
    portfolio_path.write_text(
        json.dumps(
            {
                "holdings": [
                    {
                        "证券代码": "600001",
                        "证券名称": "测试股票",
                        "持仓数量": 100,
                        "market": "CN",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    result = module.validate_portfolio_file(str(portfolio_path))

    assert result["ok"] is False
    assert any("成本价" in error for error in result["errors"])


def test_main_returns_non_zero_when_portfolio_is_invalid(tmp_path):
    module = load_module()
    portfolio_path = tmp_path / "portfolio.json"
    portfolio_path.write_text('{"holdings": "bad"}', encoding="utf-8")

    exit_code = module.main(["--portfolio", str(portfolio_path)])

    assert exit_code == 1
