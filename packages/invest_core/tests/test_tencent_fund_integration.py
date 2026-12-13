import os
import sys
import json

import pytest

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_fetcher.tencent_fund import TencentFundClient

PORTFOLIO_FIXTURE_PATH = os.path.join(
    SCRIPT_DIR, "fixtures", "portfolio-integration.json"
)


def _load_fund_codes():
    with open(PORTFOLIO_FIXTURE_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [
        h["证券代码"]
        for h in data["holdings"]
        if h.get("market") == "FUND"
    ][:5]


@pytest.mark.integration
class TestTencentFundIntegration:
    def setup_method(self):
        self.client = TencentFundClient()
        self.fund_codes = _load_fund_codes()

    def test_get_quotes_returns_data(self):
        results = self.client.get_quotes(self.fund_codes[:2])
        assert isinstance(results, list)
        assert len(results) > 0

    def test_fund_has_required_fields(self):
        results = self.client.get_quotes(self.fund_codes[:1])
        assert len(results) > 0
        required = {"Symbol", "Name", "Current", "AccumulatedNAV", "Change(%)", "UpdateTime", "Market"}
        for item in results:
            assert required.issubset(item.keys()), f"缺少字段: {required - item.keys()}"

    def test_fund_current_is_positive(self):
        results = self.client.get_quotes(self.fund_codes[:1])
        assert len(results) > 0
        for item in results:
            assert isinstance(item["Current"], (int, float))
            assert item["Current"] > 0

    def test_fund_market_is_fund(self):
        results = self.client.get_quotes(self.fund_codes[:1])
        assert len(results) > 0
        for item in results:
            assert item["Market"] == "FUND"

    def test_multiple_funds_from_portfolio(self):
        results = self.client.get_quotes(self.fund_codes)
        returned_symbols = {r["Symbol"] for r in results}
        for code in self.fund_codes:
            assert code in returned_symbols, f"基金 {code} 未返回数据"

    def test_prev_close_reasonable(self):
        results = self.client.get_quotes(self.fund_codes[:1])
        assert len(results) > 0
        for item in results:
            assert isinstance(item["PrevClose"], (int, float))
            assert item["PrevClose"] > 0
            diff_pct = abs(item["Current"] - item["PrevClose"]) / item["PrevClose"] * 100
            assert diff_pct < 20, f"净值和昨收差异过大: {diff_pct:.2f}%"
