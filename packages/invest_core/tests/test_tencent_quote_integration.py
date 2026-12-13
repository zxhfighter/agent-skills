import os
import sys
import json

import pytest

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_fetcher.tencent_quote import TencentQuoteClient

PORTFOLIO_FIXTURE_PATH = os.path.join(
    SCRIPT_DIR, "fixtures", "portfolio-integration.json"
)


def _load_portfolio():
    with open(PORTFOLIO_FIXTURE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.integration
class TestGetIndicesIntegration:
    def setup_method(self):
        self.client = TencentQuoteClient()

    def test_returns_non_empty_list(self):
        results = self.client.get_indices()
        assert isinstance(results, list)
        assert len(results) > 0

    def test_index_has_required_fields(self):
        results = self.client.get_indices()
        required = {"指数名称", "最新价", "昨收", "今开", "涨跌额", "涨跌幅(%)", "更新时间"}
        for item in results:
            assert required.issubset(item.keys()), f"缺少字段: {required - item.keys()}"

    def test_shang_zheng_index_exists(self):
        results = self.client.get_indices()
        names = [r["指数名称"] for r in results]
        assert "上证指数" in names

    def test_index_prices_are_numeric(self):
        results = self.client.get_indices()
        for item in results:
            assert isinstance(item["最新价"], (int, float))
            assert item["最新价"] > 0


@pytest.mark.integration
class TestGetQuotesIntegration:
    def setup_method(self):
        self.client = TencentQuoteClient()
        data = _load_portfolio()
        self.cn_symbols = [
            h["证券代码"]
            for h in data["holdings"]
            if h.get("market") == "CN" and len(str(h["证券代码"])) == 6
        ][:5]
        self.us_symbols = [
            h["证券代码"]
            for h in data["holdings"]
            if h.get("market") == "US"
        ][:3]

    def test_cn_quotes_returns_data(self):
        results = self.client.get_quotes(self.cn_symbols, market="CN")
        assert isinstance(results, list)
        assert len(results) > 0

    def test_cn_quote_has_required_fields(self):
        results = self.client.get_quotes(self.cn_symbols[:1], market="CN")
        assert len(results) > 0
        required = {"Symbol", "Name", "Current", "PrevClose", "Open", "Market"}
        for item in results:
            assert required.issubset(item.keys()), f"缺少字段: {required - item.keys()}"

    def test_cn_quote_current_price_positive(self):
        results = self.client.get_quotes(self.cn_symbols[:1], market="CN")
        assert len(results) > 0
        for item in results:
            assert isinstance(item["Current"], (int, float))
            assert item["Current"] > 0

    def test_us_quotes_returns_data(self):
        results = self.client.get_quotes(self.us_symbols, market="US")
        assert isinstance(results, list)
        assert len(results) > 0

    def test_us_quote_has_name(self):
        results = self.client.get_quotes(["BIDU"], market="US")
        assert len(results) > 0
        assert results[0]["Name"] != ""

    def test_mixed_market_batch(self):
        cn_results = self.client.get_quotes(self.cn_symbols[:2], market="CN")
        us_results = self.client.get_quotes(self.us_symbols[:2], market="US")
        assert len(cn_results) > 0
        assert len(us_results) > 0
