from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parent / "validate_deep_dive_report.py"


def load_module():
    spec = spec_from_file_location("validate_deep_dive_report", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_validate_inputs_accepts_basic_config():
    module = load_module()

    result = module.validate_inputs(config_path="/tmp/config.json", output_path=None)

    assert result["ok"] is True
    assert result["errors"] == []


def test_validate_inputs_rejects_non_json_config():
    module = load_module()

    result = module.validate_inputs(config_path="/tmp/config.txt", output_path=None)

    assert result["ok"] is False
    assert any("json" in error.lower() for error in result["errors"])


def test_validate_inputs_accepts_relative_output_path():
    module = load_module()

    result = module.validate_inputs(config_path="/tmp/config.json", output_path="report.html")

    assert result["ok"] is True
    assert result["errors"] == []


def test_validate_config_file_accepts_relative_path(tmp_path):
    module = load_module()
    config_path = tmp_path / "config.json"
    config_path.write_text('{"symbol": "600000", "name": "测试", "analysis_data": {}}', encoding="utf-8")
    
    # 切换到临时目录进行测试
    import os
    original_cwd = os.getcwd()
    os.chdir(str(tmp_path))
    
    try:
        result = module.validate_config_file("config.json")
        assert result["ok"] is True
        assert result["errors"] == []
    finally:
        os.chdir(original_cwd)
