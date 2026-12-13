import os
import sys
from unittest.mock import patch

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.portfolio_ledger import build_stock_entry, calculate_market_data, build_output_data, build_ledger_data


class TestBuildStockEntry:
    def test_success(self):
        holding = {"证券名称": "测试股票", "持仓数量": 100, "成本价": 8}
        quote = {"Current": 11, "PrevClose": 10}

        result = build_stock_entry(holding, quote)

        assert result["name"] == "测试股票"
        assert result["today_pnl"] == 100.0
        assert round(result["today_pct"], 2) == 10.0
        assert round(result["total_pct"], 2) == 37.5
        assert result["comment"] == "大涨"

    def test_error(self):
        holding = {"证券名称": "测试股票", "持仓数量": 100, "成本价": 8}
        quote = {"error": "获取超时"}

        result = build_stock_entry(holding, quote)

        assert result["today_pnl"] == 0.0
        assert result["comment"] == "获取超时"


class TestCalculateMarketData:
    def test_groups_by_market_and_accumulates_pnl(self):
        holdings = [
            {"证券代码": "600001", "证券名称": "A股一", "持仓数量": 100, "成本价": 8, "market": "CN"},
            {"证券代码": "AAPL", "证券名称": "美股一", "持仓数量": 5, "成本价": 100, "market": "US"},
            {"证券代码": "00700", "证券名称": "港股一", "持仓数量": 10, "成本价": 15, "market": "HK"},
        ]
        quotes = {
            "600001": {"Current": 11, "PrevClose": 10},
            "AAPL": {"Current": 120, "PrevClose": 110},
            "00700": {"Current": 22, "PrevClose": 20},
        }

        result = calculate_market_data(holdings, ["CN", "US"], quotes, "（实时）")

        assert len(result["CN"]["stocks"]) == 1
        assert result["CN"]["pnl"] == 100.0
        assert len(result["US"]["stocks"]) == 1
        assert result["US"]["pnl"] == 50.0
        assert len(result["HK"]["stocks"]) == 0
        assert result["US"]["status"] == "（实时）"


class TestBuildOutputData:
    def test_adds_cny_projection_and_sorted_holdings(self):
        period_info = {
            "date": "2026-04-03",
            "label": "美股交易时段",
            "market_dates": {"CN": "2026-04-03", "HK": "2026-04-03", "US": "2026-04-03", "FUND": "2026-04-03"},
        }
        market_data = {
            "CN": {"name": "A股", "pnl": 100.0, "stocks": [{"name": "A股二", "today_pnl": 20.0, "today_pct": 2.0, "total_pct": 5.0, "comment": "上涨"}, {"name": "A股一", "today_pnl": 80.0, "today_pct": 8.0, "total_pct": 10.0, "comment": "大涨"}], "unit": "元", "status": ""},
            "HK": {"name": "港股", "pnl": 20.0, "stocks": [{"name": "港股一", "today_pnl": 20.0, "today_pct": 10.0, "total_pct": 46.67, "comment": "大涨"}], "unit": "港元", "status": ""},
            "US": {"name": "美股", "pnl": 10.0, "stocks": [{"name": "美股一", "today_pnl": 10.0, "today_pct": 9.09, "total_pct": 20.0, "comment": "大涨"}], "unit": "美元", "status": "（实时）"},
            "FUND": {"name": "基金", "pnl": 0.0, "stocks": [], "unit": "元", "status": ""},
        }
        exchange_rates = {"HKD_TO_CNY": 0.9, "USD_TO_CNY": 7.0}

        result = build_output_data(period_info, market_data, exchange_rates)

        assert result["summary"]["total_pnl_cny"] == 188.0
        assert result["markets"]["CN"]["holdings"][0]["name"] == "A股一"
        assert result["markets"]["HK"]["holdings"][0]["today_pnl_cny"] == 18.0
        assert result["markets"]["US"]["holdings"][0]["today_pnl_cny"] == 70.0
        assert result["markets"]["US"]["status"] == "（实时）"


class TestBuildLedgerData:
    @patch("invest_core.portfolio_ledger.batch_get_quotes")
    @patch("invest_core.portfolio_ledger.get_trading_period")
    @patch("invest_core.portfolio_ledger.load_portfolio")
    @patch("invest_core.portfolio_ledger.get_exchange_rates")
    def test_build_ledger_data_orchestrates_shared_pipeline(self, mock_rates, mock_portfolio, mock_period, mock_quotes):
        mock_rates.return_value = {"HKD_TO_CNY": 0.9, "USD_TO_CNY": 7.0}
        mock_portfolio.return_value = {
            "holdings": [
                {"证券代码": "600001", "证券名称": "A股一", "持仓数量": 100, "成本价": 8, "market": "CN"},
                {"证券代码": "AAPL", "证券名称": "美股一", "持仓数量": 5, "成本价": 100, "market": "US"},
            ]
        }
        mock_period.return_value = {
            "date": "2026-04-03",
            "label": "A股交易时段",
            "market_dates": {"CN": "2026-04-03", "HK": "2026-04-02", "US": "2026-04-02", "FUND": "2026-04-02"},
            "show_markets": ["CN"],
            "us_status": "（隔夜）",
        }
        mock_quotes.return_value = {
            "600001": {"Current": 11, "PrevClose": 10},
        }

        result = build_ledger_data("dummy.json")

        assert set(result["markets"].keys()) == {"CN"}
        assert result["summary"]["total_pnl_cny"] == 100.0
        assert result["markets"]["CN"]["holdings"][0]["name"] == "A股一"
