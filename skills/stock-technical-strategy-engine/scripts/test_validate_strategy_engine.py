#!/usr/bin/env python3

from __future__ import annotations

import os
import sys
from unittest.mock import patch

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from validate_strategy_engine import validate_imports, validate_inputs


def test_validate_inputs_accepts_supported_args():
    result = validate_inputs(symbol="600519", market="CN", period="day", limit=120, risk_reward_min=1.5)

    assert result["ok"] is True
    assert result["errors"] == []


def test_validate_inputs_rejects_invalid_args():
    result = validate_inputs(symbol="", market="BTC", period="minute", limit=0, risk_reward_min=0.8)

    assert result["ok"] is False
    assert len(result["errors"]) >= 4


@patch("validate_strategy_engine.importlib.import_module")
def test_validate_imports_reports_missing_dependencies(mock_import_module):
    def fake_import(name: str):
        if name == "pandas":
            raise ImportError("missing pandas")
        return object()

    mock_import_module.side_effect = fake_import

    result = validate_imports()

    assert result["ok"] is False
    assert "缺少依赖 pandas。" in result["errors"]
