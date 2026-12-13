"""
core.data_utils.symbol 模块单元测试
"""

import pytest
import sys
import os

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_utils.symbol import (
    format_symbol_for_tencent,
    format_symbol_for_sina,
    infer_market,
    parse_symbol_prefix,
    normalize_symbol,
    symbol_upper
)


class TestFormatSymbolForTencent:
    """测试腾讯股票代码格式化"""

    def test_cn_stock_sh(self):
        assert format_symbol_for_tencent("600519", "CN") == "sh600519"

    def test_cn_stock_sz(self):
        assert format_symbol_for_tencent("000001", "CN") == "sz000001"

    def test_hk_stock(self):
        assert format_symbol_for_tencent("00700", "HK") == "hk00700"

    def test_us_stock(self):
        assert format_symbol_for_tencent("AAPL", "US") == "usAAPL"

    def test_cn_with_prefix_sh(self):
        assert format_symbol_for_tencent("sh600519", "CN") == "sh600519"

    def test_cn_with_prefix_sz(self):
        assert format_symbol_for_tencent("sz000001", "CN") == "sz000001"


class TestFormatSymbolForSina:
    """测试新浪股票代码格式化"""

    def test_cn_stock_sh(self):
        assert format_symbol_for_sina("600519", "CN") == "sh600519"

    def test_cn_stock_sz(self):
        assert format_symbol_for_sina("000001", "CN") == "sz000001"

    def test_hk_stock(self):
        assert format_symbol_for_sina("00700", "HK") == "hk00700"

    def test_us_stock(self):
        assert format_symbol_for_sina("AAPL", "US") == "usAAPL"


class TestInferMarket:
    """测试市场推断"""

    def test_us_code(self):
        assert infer_market("AAPL") == "US"
        assert infer_market("NVDA") == "US"

    def test_hk_code(self):
        assert infer_market("00700") == "HK"
        assert infer_market("12345") == "HK"

    def test_cn_code(self):
        assert infer_market("600519") == "CN"
        assert infer_market("000001") == "CN"

    def test_invalid_code(self):
        assert infer_market("123") == "CN"


class TestParseSymbolPrefix:
    """测试股票代码前缀解析"""

    def test_with_prefix_sh(self):
        assert parse_symbol_prefix("sh600519") == ("sh", "600519")

    def test_with_prefix_sz(self):
        assert parse_symbol_prefix("sz000001") == ("sz", "000001")

    def test_with_prefix_hk(self):
        assert parse_symbol_prefix("hk00700") == ("hk", "00700")

    def test_with_prefix_us(self):
        assert parse_symbol_prefix("usAAPL") == ("us", "AAPL")

    def test_without_prefix(self):
        assert parse_symbol_prefix("600519") == (None, "600519")


class TestNormalizeSymbol:
    """测试股票代码标准化"""

    def test_with_explicit_market(self):
        code, market = normalize_symbol("600519", "CN")
        assert code == "600519"
        assert market == "CN"

    def test_with_prefix_infers_market(self):
        code, market = normalize_symbol("sh600519")
        assert code == "600519"
        assert market == "CN"

    def test_us_code(self):
        code, market = normalize_symbol("AAPL")
        assert code == "AAPL"
        assert market == "US"


class TestSymbolUpper:
    """测试美股代码大写转换"""

    def test_lowercase(self):
        assert symbol_upper("aapl") == "AAPL"

    def test_uppercase(self):
        assert symbol_upper("AAPL") == "AAPL"

    def test_mixed(self):
        assert symbol_upper("NvDa") == "NVDA"

    def test_number(self):
        assert symbol_upper("600519") == "600519"
