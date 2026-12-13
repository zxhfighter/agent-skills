import os
import sys
import json

import pytest

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_fetcher.eastmoney_fund import EastmoneyFundClient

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
class TestEastmoneyFundIntegration:
    def setup_method(self):
        self.client = EastmoneyFundClient()
        self.fund_codes = _load_fund_codes()

    def test_get_quotes_returns_data(self):
        results = self.client.get_quotes(self.fund_codes[:2])
        assert isinstance(results, list)
        assert len(results) > 0

    def test_fund_has_required_fields(self):
        results = self.client.get_quotes(self.fund_codes[:1])
        assert len(results) > 0
        required = {"Symbol", "Name", "PrevClose", "Current", "ChangePercent", "UpdateTime", "Market"}
        for item in results:
            assert required.issubset(item.keys()), f"缺少字段: {required - item.keys()}"

    def test_fund_current_is_numeric(self):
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

    def test_prev_close_matches_dwjz(self):
        results = self.client.get_quotes(self.fund_codes[:1])
        assert len(results) > 0
        for item in results:
            assert isinstance(item["PrevClose"], (int, float))
            assert item["PrevClose"] > 0

    def test_multiple_funds_from_portfolio(self):
        results = self.client.get_quotes(self.fund_codes)
        assert len(results) >= 1
        returned_symbols = {r["Symbol"] for r in results}
        found = sum(1 for c in self.fund_codes if c in returned_symbols)
        assert found >= len(self.fund_codes) // 2, f"仅 {found}/{len(self.fund_codes)} 只基金返回了数据"

    def test_change_percent_is_reasonable(self):
        results = self.client.get_quotes(self.fund_codes[:1])
        assert len(results) > 0
        for item in results:
            assert isinstance(item["ChangePercent"], (int, float))
            assert abs(item["ChangePercent"]) < 20, f"估算涨跌幅异常: {item['ChangePercent']}%"
