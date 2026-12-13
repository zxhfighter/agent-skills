import sys
import os
from datetime import datetime
from unittest.mock import patch

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.config import settings
from invest_core.data_fetcher.tencent_client import TencentClient


MOCK_KLINE_RAW_DATA = {
    "code": 0,
    "data": {
        "sh603727": {
            "qfqday": [
                ["2026-03-27", "20.430", "21.080", "21.100", "19.910", "171568.000"],
                ["2026-03-30", "20.850", "20.200", "20.880", "20.040", "138229.000"],
            ]
        }
    },
}


class TestParseKlineResponse:

    def setup_method(self):
        with patch.object(TencentClient, "__init__", lambda self: None):
            self.client = TencentClient()

    def test_parse_result_length(self):
        result = self.client._parse_kline_response(
            MOCK_KLINE_RAW_DATA, "sh603727", "day", "qfq"
        )
        assert result is not None
        assert len(result) == 2

    def test_parse_first_record_date(self):
        result = self.client._parse_kline_response(
            MOCK_KLINE_RAW_DATA, "sh603727", "day", "qfq"
        )
        assert result[0]["Date"] == "2026-03-27"

    def test_parse_first_record_ohlcv(self):
        result = self.client._parse_kline_response(
            MOCK_KLINE_RAW_DATA, "sh603727", "day", "qfq"
        )
        assert result[0]["Open"] == 20.43
        assert result[0]["Close"] == 21.08
        assert result[0]["High"] == 21.1
        assert result[0]["Low"] == 19.91
        assert result[0]["Volume"] == 171568.0

    def test_parse_second_record_ohlcv(self):
        result = self.client._parse_kline_response(
            MOCK_KLINE_RAW_DATA, "sh603727", "day", "qfq"
        )
        assert result[1]["Date"] == "2026-03-30"
        assert result[1]["Open"] == 20.85
        assert result[1]["Close"] == 20.2
        assert result[1]["High"] == 20.88
        assert result[1]["Low"] == 20.04
        assert result[1]["Volume"] == 138229.0

    def test_parse_returns_none_for_missing_symbol(self):
        result = self.client._parse_kline_response(
            MOCK_KLINE_RAW_DATA, "sz000001", "day", "qfq"
        )
        assert result is None

    def test_parse_returns_none_for_empty_data(self):
        raw = {"code": 0, "data": {"sh603727": {}}}
        result = self.client._parse_kline_response(raw, "sh603727", "day", "qfq")
        assert result is None


class TestGetKline:

    def setup_method(self):
        with patch.object(TencentClient, "__init__", lambda self: None):
            self.client = TencentClient()

    @patch.object(TencentClient, "_request")
    def test_get_kline_success(self, mock_request):
        mock_request.return_value = {
            "code": 0,
            "data": {
                "sh603727": {
                    "qfqday": [
                        ["2026-03-27", "20.430", "21.080", "21.100", "19.910", "171568.000"],
                        ["2026-03-30", "20.850", "20.200", "20.880", "20.040", "138229.000"],
                    ]
                }
            },
        }
        result = self.client.get_kline("603727", market="CN", use_cache=False)
        assert result.status == "success"
        assert result.data is not None
        assert len(result.data) == 2
        assert result.data[0]["Open"] == 20.43
        assert result.data[0]["Close"] == 21.08

    @patch.object(TencentClient, "_request")
    def test_get_kline_error_when_request_returns_none(self, mock_request):
        mock_request.return_value = None
        result = self.client.get_kline("002714", market="CN", use_cache=False)
        assert result.status == "error"
        assert "无响应数据" in result.error

    @patch.object(TencentClient, "_request")
    def test_get_kline_error_when_code_not_zero(self, mock_request):
        mock_request.return_value = {"code": -1, "msg": "参数错误"}
        result = self.client.get_kline("603727", market="CN", use_cache=False)
        assert result.status == "error"
        assert "接口返回异常" in result.error

    @patch.object(TencentClient, "_request")
    def test_get_kline_error_when_no_kline_data(self, mock_request):
        mock_request.return_value = {
            "code": 0,
            "data": {"sh603727": {}},
        }
        result = self.client.get_kline("603727", market="CN", use_cache=False)
        assert result.status == "error"
        assert "未找到" in result.error

    @patch("invest_core.data_fetcher.tencent_client.load_json")
    @patch.object(TencentClient, "_request")
    def test_get_kline_uses_core_cache(self, mock_request, mock_load_json):
        mock_load_json.return_value = [
            {"Date": "2026-03-27", "Open": 20.43, "Close": 21.08, "High": 21.1, "Low": 19.91, "Volume": 171568.0}
        ]
        result = self.client.get_kline("603727", market="CN", use_cache=True, cache_ttl=300)
        assert result.status == "success"
        assert result.data is not None
        assert len(result.data) == 1
        mock_request.assert_not_called()

    @patch("invest_core.data_fetcher.tencent_client.save_json")
    @patch("invest_core.data_fetcher.tencent_client.load_json")
    @patch.object(TencentClient, "_request")
    def test_get_kline_saves_core_cache_on_remote_success(self, mock_request, mock_load_json, mock_save_json):
        mock_load_json.return_value = None
        mock_request.return_value = {
            "code": 0,
            "data": {
                "sh603727": {
                    "qfqday": [
                        ["2026-03-27", "20.430", "21.080", "21.100", "19.910", "171568.000"]
                    ]
                }
            },
        }
        result = self.client.get_kline("603727", market="CN", use_cache=True, cache_ttl=300)
        assert result.status == "success"
        mock_save_json.assert_called_once()


class TestSmartCacheTTL:

    def setup_method(self):
        with patch.object(TencentClient, "__init__", lambda self: None):
            self.client = TencentClient()

    def test_resolve_cache_ttl_respects_explicit_override(self):
        ttl = self.client._resolve_cache_ttl("CN", "day", cache_ttl=123, now=datetime(2026, 4, 2, 10, 0))
        assert ttl == 123

    def test_resolve_cache_ttl_for_day_intraday(self):
        ttl = self.client._resolve_cache_ttl("CN", "day", now=datetime(2026, 4, 2, 10, 0))
        assert ttl == settings.api.KLINE_TTL_INTRADAY_SECONDS

    def test_resolve_cache_ttl_for_day_post_close(self):
        ttl = self.client._resolve_cache_ttl("CN", "day", now=datetime(2026, 4, 2, 16, 0))
        assert ttl == settings.api.KLINE_TTL_POST_CLOSE_SECONDS

    def test_resolve_cache_ttl_for_day_non_trading(self):
        ttl = self.client._resolve_cache_ttl("CN", "day", now=datetime(2026, 4, 4, 10, 0))
        assert ttl == settings.api.KLINE_TTL_NON_TRADING_SECONDS

    def test_resolve_cache_ttl_for_week(self):
        ttl = self.client._resolve_cache_ttl("CN", "week", now=datetime(2026, 4, 2, 10, 0))
        assert ttl == settings.api.KLINE_TTL_WEEK_SECONDS

    def test_resolve_cache_ttl_for_month(self):
        ttl = self.client._resolve_cache_ttl("CN", "month", now=datetime(2026, 4, 2, 10, 0))
        assert ttl == settings.api.KLINE_TTL_MONTH_SECONDS
