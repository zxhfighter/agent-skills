#!/usr/bin/env python3

import json
import os
import sys
import unittest
from io import StringIO
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ledger

# 单元测试禁止打网络：跳过 core 出账前的 gist 持仓同步
os.environ.setdefault("PORTFOLIO_NO_SYNC", "1")


FIXTURE_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "fixtures",
    "ledger-snapshots",
)


class TestLedgerSnapshots(unittest.TestCase):

    def load_fixture(self, file_name):
        file_path = os.path.join(FIXTURE_DIR, file_name)
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def replay_snapshot(self, snapshot):
        with patch("ledger.get_exchange_rates", return_value=snapshot["exchange_rates"]):
            with patch("ledger.load_portfolio", return_value=snapshot["portfolio"]):
                with patch("ledger.get_trading_period", return_value=snapshot["period_info"]):
                    with patch("ledger.batch_get_quotes", return_value=snapshot["quotes"]):
                        buffer = StringIO()
                        with patch("sys.stdout", buffer):
                            ledger.process_ledger("snapshot.json", output_json=True)
                        return json.loads(buffer.getvalue())

    def normalize_snapshot(self, value):
        if isinstance(value, float):
            return round(value, 6)
        if isinstance(value, list):
            return [self.normalize_snapshot(item) for item in value]
        if isinstance(value, dict):
            return {key: self.normalize_snapshot(item) for key, item in value.items()}
        return value

    def project_actual_to_expected(self, actual, expected):
        if isinstance(expected, dict) and isinstance(actual, dict):
            return {
                key: self.project_actual_to_expected(actual[key], value)
                for key, value in expected.items()
                if key in actual
            }
        if isinstance(expected, list) and isinstance(actual, list):
            return [
                self.project_actual_to_expected(actual_item, expected_item)
                for actual_item, expected_item in zip(actual, expected)
            ]
        return actual

    def build_quotes_from_report(self, fixture, portfolio):
        holdings_by_name = {holding["证券名称"]: holding for holding in portfolio["holdings"]}
        quotes = {}
        for market in ["CN", "HK", "US"]:
            for name, item in fixture["markets"][market]["holdings"].items():
                holding = holdings_by_name[name]
                count = holding["持仓数量"]
                pnl = item["today_pnl"]
                pct = item["today_pct"]
                delta = pnl / count
                prev = delta / (pct / 100)
                curr = prev + delta
                quotes[holding["证券代码"]] = {
                    "Symbol": holding["证券代码"],
                    "Current": curr,
                    "PrevClose": prev,
                }
        return quotes

    def assert_order_matches_report(self, actual_holdings, expected_market):
        expected_names = expected_market["names_in_order"]
        expected_scores = expected_market["holdings"]
        actual_names = [item["name"] for item in actual_holdings]
        self.assertEqual(set(actual_names), set(expected_names))

        expected_groups = []
        current_group = []
        current_pnl = None
        for name in expected_names:
            pnl = round(expected_scores[name]["today_pnl"], 2)
            if current_group and pnl != current_pnl:
                expected_groups.append(current_group)
                current_group = []
            current_group.append(name)
            current_pnl = pnl
        if current_group:
            expected_groups.append(current_group)

        actual_index = 0
        for group in expected_groups:
            group_len = len(group)
            actual_group = actual_names[actual_index:actual_index + group_len]
            self.assertEqual(set(actual_group), set(group))
            actual_index += group_len

    def test_snapshot_replay_matches_expected_output(self):
        for file_name in sorted(os.listdir(FIXTURE_DIR)):
            if file_name == "real-stock-only-2026-04-01.json":
                continue
            if not file_name.endswith(".json"):
                continue
            snapshot = self.load_fixture(file_name)
            with self.subTest(file_name=file_name):
                expected = self.normalize_snapshot(snapshot["expected_output"])
                actual = self.normalize_snapshot(
                    self.project_actual_to_expected(self.replay_snapshot(snapshot), expected)
                )
                self.assertEqual(actual, expected)

    def test_real_stock_only_2026_04_01_replay(self):
        fixture = self.load_fixture("real-stock-only-2026-04-01.json")
        portfolio = fixture["portfolio"]
        quotes = self.build_quotes_from_report(fixture, portfolio)

        with patch("ledger.get_exchange_rates", return_value=fixture["exchange_rates"]):
            with patch("ledger.load_portfolio", return_value=portfolio):
                with patch("ledger.get_trading_period", return_value=fixture["period_info"]):
                    with patch("ledger.batch_get_quotes", return_value=quotes):
                        buffer = StringIO()
                        with patch("sys.stdout", buffer):
                            ledger.process_ledger("snapshot.json", output_json=True)
                        result = json.loads(buffer.getvalue())

        self.assertAlmostEqual(result["summary"]["total_pnl_cny"], fixture["summary"]["total_pnl_cny"], places=2)
        self.assertEqual(result["summary"]["date"], fixture["summary"]["date"])
        self.assertEqual(result["summary"]["period"], fixture["period_info"]["label"])

        self.assertAlmostEqual(result["markets"]["CN"]["pnl"], fixture["markets"]["CN"]["pnl"], places=2)
        self.assertAlmostEqual(result["markets"]["HK"]["pnl"], fixture["markets"]["HK"]["pnl"], places=2)
        self.assertAlmostEqual(result["markets"]["HK"]["pnl_cny"], fixture["markets"]["HK"]["pnl_cny"], places=2)
        self.assertAlmostEqual(result["markets"]["US"]["pnl"], fixture["markets"]["US"]["pnl"], places=2)
        self.assertAlmostEqual(result["markets"]["US"]["pnl_cny"], fixture["markets"]["US"]["pnl_cny"], places=2)

        self.assert_order_matches_report(result["markets"]["CN"]["holdings"], fixture["markets"]["CN"])
        self.assert_order_matches_report(result["markets"]["HK"]["holdings"], fixture["markets"]["HK"])
        self.assert_order_matches_report(result["markets"]["US"]["holdings"], fixture["markets"]["US"])

        holdings_by_market = {
            market: {item["name"]: item for item in result["markets"][market]["holdings"]}
            for market in ["CN", "HK", "US"]
        }

        for market in ["CN", "HK", "US"]:
            for name, expected in fixture["markets"][market]["holdings"].items():
                actual = holdings_by_market[market][name]
                self.assertAlmostEqual(actual["today_pnl"], expected["today_pnl"], places=2)
                self.assertAlmostEqual(actual["today_pct"], expected["today_pct"], places=2)

        self.assertEqual(holdings_by_market["CN"]["贵州茅台"]["comment"], "大涨")
        self.assertEqual(holdings_by_market["CN"]["宁德时代"]["comment"], "大跌")
        self.assertEqual(holdings_by_market["HK"]["美团-W"]["comment"], "下跌")
        self.assertEqual(holdings_by_market["US"]["苹果"]["comment"], "上涨")


if __name__ == "__main__":
    unittest.main()
