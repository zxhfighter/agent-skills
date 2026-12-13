import pytest
import sys
import os
from datetime import datetime
from unittest.mock import patch

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.trading_calendar.calendar import (
    is_a_stock_trading_day,
    is_hk_stock_trading_day,
    is_us_stock_trading_day,
    get_previous_trading_day,
    query_trading_calendar,
    _parse_date,
)


class TestIsAStockTradingDay:

    def test_normal_weekday(self):
        assert is_a_stock_trading_day(datetime(2026, 4, 2)) is True

    def test_weekend_saturday(self):
        assert is_a_stock_trading_day(datetime(2026, 4, 11)) is False

    def test_weekend_sunday(self):
        assert is_a_stock_trading_day(datetime(2026, 4, 12)) is False

    def test_holiday_new_year(self):
        assert is_a_stock_trading_day(datetime(2026, 1, 1)) is False

    def test_holiday_spring_festival(self):
        assert is_a_stock_trading_day(datetime(2026, 2, 17)) is False

    def test_holiday_qingming(self):
        assert is_a_stock_trading_day(datetime(2026, 4, 4)) is False

    def test_holiday_national_day(self):
        assert is_a_stock_trading_day(datetime(2026, 10, 1)) is False

    def test_weekend_holiday_jan4(self):
        # 上交所 2026 公告：1月4日（周日）为「周末休市」——国务院调休上班日 ≠ 交易日
        assert is_a_stock_trading_day(datetime(2026, 1, 4)) is False

    def test_weekend_holiday_feb14(self):
        assert is_a_stock_trading_day(datetime(2026, 2, 14)) is False

    def test_weekend_holiday_feb28(self):
        assert is_a_stock_trading_day(datetime(2026, 2, 28)) is False

    def test_weekend_holiday_sep20(self):
        assert is_a_stock_trading_day(datetime(2026, 9, 20)) is False

    def test_weekend_holiday_oct10(self):
        assert is_a_stock_trading_day(datetime(2026, 10, 10)) is False


class TestIsHkStockTradingDay:

    def test_normal_weekday(self):
        assert is_hk_stock_trading_day(datetime(2026, 4, 2)) is True

    def test_weekend(self):
        assert is_hk_stock_trading_day(datetime(2026, 4, 11)) is False

    def test_holiday_new_year(self):
        assert is_hk_stock_trading_day(datetime(2026, 1, 1)) is False

    def test_holiday_lunar_new_year(self):
        assert is_hk_stock_trading_day(datetime(2026, 2, 16)) is False

    def test_holiday_good_friday(self):
        assert is_hk_stock_trading_day(datetime(2026, 4, 3)) is False

    def test_holiday_easter_monday(self):
        assert is_hk_stock_trading_day(datetime(2026, 4, 6)) is False

    def test_holiday_ching_ming_substitution(self):
        assert is_hk_stock_trading_day(datetime(2026, 4, 7)) is False

    def test_holiday_christmas(self):
        assert is_hk_stock_trading_day(datetime(2026, 12, 25)) is False

    def test_holiday_buddha(self):
        assert is_hk_stock_trading_day(datetime(2026, 5, 23)) is False

    def test_holiday_handover(self):
        assert is_hk_stock_trading_day(datetime(2026, 7, 1)) is False


class TestIsUsStockTradingDay:

    def test_normal_weekday(self):
        assert is_us_stock_trading_day(datetime(2026, 4, 2)) is True

    def test_weekend(self):
        assert is_us_stock_trading_day(datetime(2026, 4, 11)) is False

    def test_holiday_mlk_day(self):
        assert is_us_stock_trading_day(datetime(2026, 1, 19)) is False

    def test_holiday_good_friday(self):
        assert is_us_stock_trading_day(datetime(2026, 4, 3)) is False

    def test_holiday_thanksgiving(self):
        assert is_us_stock_trading_day(datetime(2026, 11, 26)) is False

    def test_holiday_independence_day_observed(self):
        assert is_us_stock_trading_day(datetime(2026, 7, 3)) is False

    def test_holiday_juneteenth(self):
        assert is_us_stock_trading_day(datetime(2026, 6, 19)) is False


class TestGetPreviousTradingDay:

    def test_cn_normal(self):
        assert get_previous_trading_day(datetime(2026, 4, 3), "CN") == "2026-04-02"

    def test_cn_after_weekend(self):
        assert get_previous_trading_day(datetime(2026, 4, 13), "CN") == "2026-04-10"

    def test_cn_after_holiday(self):
        assert get_previous_trading_day(datetime(2026, 4, 7), "CN") == "2026-04-03"

    def test_hk_normal(self):
        assert get_previous_trading_day(datetime(2026, 4, 3), "HK") == "2026-04-02"

    def test_hk_after_christmas(self):
        assert get_previous_trading_day(datetime(2026, 12, 28), "HK") == "2026-12-24"

    def test_us_normal(self):
        assert get_previous_trading_day(datetime(2026, 4, 2), "US") == "2026-04-01"

    def test_us_after_good_friday(self):
        assert get_previous_trading_day(datetime(2026, 4, 6), "US") == "2026-04-02"

    def test_invalid_market(self):
        assert get_previous_trading_day(datetime(2026, 4, 3), "INVALID") is None

    def test_cn_spring_festival_return(self):
        # 2/14 是「周末休市」（非交易日），春节后首个交易日回溯到 2/13（周五）
        assert get_previous_trading_day(datetime(2026, 2, 24), "CN") == "2026-02-13"


class TestParseDate:

    def test_dash_format(self):
        assert _parse_date("2026-04-03") == datetime(2026, 4, 3)

    def test_compact_format(self):
        assert _parse_date("20260403") == datetime(2026, 4, 3)

    def test_invalid_format(self):
        with pytest.raises(ValueError):
            _parse_date("2026/04/03")


class TestQueryTradingCalendar:

    def test_with_date_str(self):
        result = query_trading_calendar("2026-04-03")
        assert result["date"] == "2026-04-03"
        assert result["markets"]["CN"]["is_trading_day"] is True
        assert result["markets"]["US"]["is_trading_day"] is False
        assert "prev_trading_day" in result["markets"]["CN"]

    def test_weekend(self):
        result = query_trading_calendar("2026-04-05")
        assert result["date"] == "2026-04-05"
        for code in ["CN", "HK", "US"]:
            assert result["markets"][code]["is_trading_day"] is False

    def test_holiday_cross_market(self):
        result = query_trading_calendar("2026-02-17")
        assert result["markets"]["CN"]["is_trading_day"] is False
        assert result["markets"]["HK"]["is_trading_day"] is False
        assert result["markets"]["US"]["is_trading_day"] is True

    def test_invalid_date(self):
        result = query_trading_calendar("not-a-date")
        assert "error" in result

    def test_default_date(self):
        mock_now = datetime(2026, 4, 3, 14, 30, 0)
        with patch("invest_core.trading_calendar.calendar.datetime") as mock_dt:
            mock_dt.now.return_value = mock_now
            mock_dt.strptime = datetime.strptime
            mock_dt.side_effect = lambda *args, **kw: datetime(*args, **kw)
            result = query_trading_calendar()
            assert result["date"] == "2026-04-03"

    def test_all_markets_present(self):
        result = query_trading_calendar("2026-04-02")
        assert set(result["markets"].keys()) == {"CN", "HK", "US"}

    def test_market_has_name(self):
        result = query_trading_calendar("2026-04-02")
        assert result["markets"]["CN"]["name"] == "A股"
        assert result["markets"]["HK"]["name"] == "港股"
        assert result["markets"]["US"]["name"] == "美股"

    def test_compact_date_format(self):
        result = query_trading_calendar("20260403")
        assert result["date"] == "2026-04-03"
