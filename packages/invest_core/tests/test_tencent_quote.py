import pytest
import sys
import os
from unittest.mock import patch, MagicMock

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_fetcher.tencent_quote import TencentQuoteClient


def _make_index_text():
    return (
        'v_sh000001="1~上证指数~000001~3876.34~3919.29~3927.59~327143847~0~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~~20260403130512~-42.95~-1.10~3929.53~3875.92~3876.34/327143847/474797673474~327143847~47479767~0.68~16.87~~3929.53~3875.92~1.37~597045.93~636929.64~0.00~-1~-1~1.08";'
    )


def _make_quote_text():
    return (
        'v_sh603727="1~博迈科~603727~19.97~21.01~20.90~108274~52330~55924~19.97~642~19.96~1~19.95~500~19.94~1~19.91~5~19.98~2~19.99~61~20.00~2~20.01~57~20.02~1~~20260403130506~-1.04~-4.95~20.98~19.82~19.97/108274/217906280~108274~21791~3.84~91.56~~20.98~19.82~5.52~56.26~56.26~1.76~23.11~18.91~1.26";'
    )


@pytest.fixture
def client():
    with patch.object(TencentQuoteClient, "__init__", lambda self, **kw: None):
        c = TencentQuoteClient()
        c.max_retries = 3
        c.timeout = 10
        c.limiter = MagicMock()
        c.breaker = MagicMock()
        c.session = MagicMock()
        return c


class TestParseIndices:

    def test_parse_single_index(self, client):
        text = _make_index_text()
        results = client._parse_indices(text)
        assert len(results) == 1
        item = results[0]
        assert item["指数名称"] == "上证指数"
        assert item["最新价"] == 3876.34
        assert item["昨收"] == 3919.29
        assert item["今开"] == 3927.59
        assert item["涨跌额"] == -42.95
        assert item["涨跌幅(%)"] == -1.10
        assert item["更新时间"] == "20260403130512"
        assert item["市场"] == "A股"
        assert item["标识"] == "sh000001"

    def test_parse_empty_text(self, client):
        results = client._parse_indices("")
        assert results == []

    def test_parse_invalid_line_skipped(self, client):
        text = 'invalid_line_without_equals;' + _make_index_text()
        results = client._parse_indices(text)
        assert len(results) == 1

    def test_parse_too_few_fields_skipped(self, client):
        text = 'v_sh000001="1~foo~bar";'
        results = client._parse_indices(text)
        assert results == []


class TestParseQuotes:

    def test_parse_single_quote(self, client):
        text = _make_quote_text()
        query_items = [
            {"market": "CN", "original_symbol": "603727", "tencent_symbol": "sh603727"}
        ]
        results = client._parse_quotes(text, query_items)
        assert len(results) == 1
        item = results[0]
        assert item["Name"] == "博迈科"
        assert item["Current"] == 19.97
        assert item["PrevClose"] == 21.01
        assert item["Open"] == 20.9
        assert item["Symbol"] == "603727"
        assert item["Market"] == "CN"

    def test_parse_empty_text(self, client):
        query_items = [
            {"market": "CN", "original_symbol": "603727", "tencent_symbol": "sh603727"}
        ]
        results = client._parse_quotes("", query_items)
        assert results == []

    def test_parse_unknown_symbol_skipped(self, client):
        text = _make_quote_text()
        query_items = [
            {"market": "CN", "original_symbol": "000001", "tencent_symbol": "sz000001"}
        ]
        results = client._parse_quotes(text, query_items)
        assert results == []

    def test_parse_pv_none_skipped(self, client):
        text = 'v_sh603727="pv_none_1";'
        query_items = [
            {"market": "CN", "original_symbol": "603727", "tencent_symbol": "sh603727"}
        ]
        results = client._parse_quotes(text, query_items)
        assert results == []


class TestGetIndices:

    def test_get_indices_returns_list(self, client):
        with patch.object(client, "_request", return_value=_make_index_text()):
            results = client.get_indices()
            assert isinstance(results, list)
            assert len(results) == 1
            assert results[0]["指数名称"] == "上证指数"

    def test_get_indices_empty_response(self, client):
        with patch.object(client, "_request", return_value=None):
            results = client.get_indices()
            assert results == []


class TestGetQuotes:

    def test_get_quotes_with_portfolio(self, client):
        cn_text = _make_quote_text()
        cn_text += (
            'v_sz002714="51~牧原股份~002714~42.85~43.65~43.43~175521~87847~87551~42.85~3~42.84~50~42.83~28~42.82~5~42.81~7~42.86~2~42.87~6~42.88~18~42.89~34~42.90~69~~20260403130509~-0.80~-1.83~43.50~42.70~42.85/175521/756084981~175521~75608~0.46~15.97~~43.50~42.70~1.83~1628.38~2473.73~3.23~48.02~39.29~0.67";'
        )

        cn_text += (
            'v_usBIDU="200~百度~BIDU.OQ~110.96~111.90~108.61~955353~0~0~110.75~400~0~0~0~0~0~0~0~0~110.98~900~0~0~0~0~0~0~0~0~~2026-04-02 16:00:02~-0.94~-0.84~111.94~108.50~USD~955353~105377508~0.28~66.06~~66.06~1:8~3.08~295.65582~377.54435~Baidu Inc~1.68~165.30~74.71~-500~0.98~~377.54435~-15.08~0.96~GP~1.75~1.06~-6.76~-5.91~-24.22~340252659~266452610~0.63~66.06~~110.30~~~";'
        )

        query_items = [
            {"market": "CN", "original_symbol": "603727", "tencent_symbol": "sh603727"},
            {"market": "CN", "original_symbol": "002714", "tencent_symbol": "sz002714"},
            {"market": "US", "original_symbol": "BIDU", "tencent_symbol": "usBIDU"},
        ]

        with patch.object(client, "_request", return_value=cn_text), \
             patch("invest_core.data_fetcher.tencent_quote.format_symbol_for_tencent", side_effect=lambda s, m: {"603727": "sh603727", "002714": "sz002714", "BIDU": "usBIDU"}[s]), \
             patch("invest_core.data_fetcher.tencent_quote.infer_market", side_effect=lambda s: {"603727": "CN", "002714": "CN", "BIDU": "US"}[s]):
            results = client.get_quotes(["603727", "002714", "BIDU"], market="AUTO")
            assert len(results) == 3
            symbols = [r["Symbol"] for r in results]
            assert "603727" in symbols
            assert "002714" in symbols
            assert "BIDU" in symbols

    def test_get_quotes_empty_response(self, client):
        with patch.object(client, "_request", return_value=None), \
             patch("invest_core.data_fetcher.tencent_quote.format_symbol_for_tencent", return_value="sh603727"), \
             patch("invest_core.data_fetcher.tencent_quote.infer_market", return_value="CN"):
            results = client.get_quotes(["603727"], market="AUTO")
            assert results == [{"error": "请求失败，无响应数据"}]

    def test_get_quotes_empty_symbols(self, client):
        results = client.get_quotes([])
        assert results == []
