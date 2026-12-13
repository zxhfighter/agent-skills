from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "batch_run.py"


def load_module():
    spec = spec_from_file_location("batch_run", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_build_command_targets_fetch_all_script():
    module = load_module()

    command = module.build_command("600519", market="CN")

    assert command[-4:] == ["scripts/fetch_all.py", "600519", "--market", "CN"]


def test_default_codes_are_not_empty():
    module = load_module()

    assert module.DEFAULT_CODES
