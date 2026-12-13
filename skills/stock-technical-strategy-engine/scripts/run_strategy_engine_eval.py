#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import sys

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from strategy_engine import analyze_dataframe


def load_eval_scenarios(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def evaluate_scenarios(scenarios: list[dict]) -> dict:
    cases: list[dict] = []
    passed = 0

    for scenario in scenarios:
        report = analyze_dataframe(
            pd.DataFrame(scenario["data"]),
            symbol=scenario["symbol"],
            market=scenario.get("market", "CN"),
        )
        matched_templates = {item["template"] for item in report["matches"]}
        template_pass = all(template in matched_templates for template in scenario["expected_templates"])
        decision_pass = report["summary"]["decision"] == scenario["expected_decision"]
        case_passed = template_pass and decision_pass
        if case_passed:
            passed += 1

        cases.append(
            {
                "name": scenario["name"],
                "symbol": scenario["symbol"],
                "expected_decision": scenario["expected_decision"],
                "actual_decision": report["summary"]["decision"],
                "expected_templates": scenario["expected_templates"],
                "actual_templates": sorted(matched_templates),
                "passed": case_passed,
            }
        )

    return {
        "summary": {
            "total": len(scenarios),
            "passed": passed,
            "failed": len(scenarios) - passed,
        },
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the minimal eval suite for stock-technical-strategy-engine.")
    parser.add_argument(
        "--scenario-file",
        default=os.path.join(SCRIPT_DIR, "fixtures", "minimal-scenarios.json"),
        help="Scenario JSON file path.",
    )
    args = parser.parse_args(argv)

    report = evaluate_scenarios(load_eval_scenarios(args.scenario_file))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
