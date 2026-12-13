#!/usr/bin/env python3

from __future__ import annotations

import os
import sys
from unittest.mock import patch

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from run_strategy_engine_eval import evaluate_scenarios, load_eval_scenarios


def test_load_eval_scenarios_reads_fixture_file():
    scenarios = load_eval_scenarios(
        os.path.join(SCRIPT_DIR, "fixtures", "minimal-scenarios.json")
    )

    assert len(scenarios) >= 3
    assert scenarios[0]["name"]


@patch("run_strategy_engine_eval.analyze_dataframe")
def test_evaluate_scenarios_marks_expected_template_matches(mock_analyze):
    mock_analyze.return_value = {
        "meta": {"symbol": "600519"},
        "summary": {"decision": "buy"},
        "matches": [
            {"template": "strategy-520-pullback", "matched": True, "bias": "buy"},
            {"template": "volume-breakout", "matched": True, "bias": "buy"},
        ],
    }

    scenarios = [
        {
            "name": "520 + breakout",
            "symbol": "600519",
            "expected_decision": "buy",
            "expected_templates": ["strategy-520-pullback", "volume-breakout"],
            "data": [{"Date": "2026-01-01", "Close": 10.0}],
        }
    ]

    report = evaluate_scenarios(scenarios)

    assert report["summary"]["passed"] == 1
    assert report["cases"][0]["passed"] is True
