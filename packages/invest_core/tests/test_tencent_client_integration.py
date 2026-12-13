import os
import sys
import json

import pytest

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_fetcher.tencent_client import TencentClient

PORTFOLIO_FIXTURE_PATH = os.path.join(
    SCRIPT_DIR, "fixtures", "portfolio-integration.json"
)


def _load_cn_symbols():
    with open(PORTFOLIO_FIXTURE_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [
        h["证券代码"]
        for h in data["holdings"]
        if h.get("market") == "CN" and len(str(h["证券代码"])) == 6
    ][:5]


@pytest.mark.integration
class TestTencentClientKlineIntegration:
    def setup_method(self):
        self.client = TencentClient()
        self.symbols = _load_cn_symbols()

    def test_get_kline_returns_success(self):
        symbol = self.symbols[0]
        result = self.client.get_kline(symbol, market="CN")
        assert result.status == "success", f"获取 {symbol} K线失败: {result.error}"
        assert result.data is not None
        assert len(result.data) > 0

    def test_kline_data_has_required_fields(self):
        symbol = self.symbols[0]
        result = self.client.get_kline(symbol, market="CN")
        assert result.status == "success"
        required = {"Date", "Open", "High", "Low", "Close", "Volume"}
        for record in result.data:
            assert required.issubset(record.keys()), f"缺少字段: {required - record.keys()}"

    def test_kline_ohlcv_values_are_numeric(self):
        symbol = self.symbols[0]
        result = self.client.get_kline(symbol, market="CN")
        assert result.status == "success"
        for record in result.data:
            assert isinstance(record["Open"], (int, float))
            assert isinstance(record["Close"], (int, float))
            assert isinstance(record["High"], (int, float))
            assert isinstance(record["Low"], (int, float))
            assert isinstance(record["Volume"], (int, float))
            assert record["High"] >= record["Low"]

    def test_multiple_cn_symbols(self):
        for symbol in self.symbols[:3]:
            result = self.client.get_kline(symbol, market="CN")
            assert result.status == "success", f"{symbol} 失败: {result.error}"
            assert len(result.data) > 0
