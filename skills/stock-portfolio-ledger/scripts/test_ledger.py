#!/usr/bin/env python3

import json
import os
import sys
import unittest
from datetime import datetime
from io import StringIO
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ledger

# 单元测试禁止打网络：跳过 core 出账前的 gist 持仓同步（否则每次跑测试都要连 GitHub）
os.environ.setdefault("PORTFOLIO_NO_SYNC", "1")


class TestGetTradingPeriod(unittest.TestCase):

    @patch("ledger.query_trading_calendar")
    @patch("ledger.get_beijing_time")
    def test_pre_market_uses_previous_trading_day(self, mock_now, mock_calendar):
        mock_now.return_value = datetime(2026, 4, 7, 8, 0, 0)
        mock_calendar.return_value = {
            "markets": {
                "CN": {"is_trading_day": True, "prev_trading_day": "2026-04-03"},
                "HK": {"is_trading_day": True, "prev_trading_day": "2026-04-03"},
                "US": {"is_trading_day": True, "prev_trading_day": "2026-04-06"},
            }
        }

        result = ledger.get_trading_period()

        self.assertEqual(result["period"], "pre_market")
        self.assertEqual(result["date"], "2026-04-06")
        self.assertEqual(result["show_markets"], ["CN", "HK", "US", "FUND"])
        self.assertEqual(result["us_status"], "（隔夜）")
        self.assertEqual(
            result["market_dates"],
            {"CN": "2026-04-03", "HK": "2026-04-03", "US": "2026-04-06", "FUND": "2026-04-03"},
        )

    @patch("ledger.query_trading_calendar")
    @patch("ledger.get_beijing_time")
    def test_cn_market_only_shows_open_cn_hk_markets(self, mock_now, mock_calendar):
        mock_now.return_value = datetime(2026, 4, 3, 10, 0, 0)
        mock_calendar.return_value = {
            "markets": {
                "CN": {"is_trading_day": True, "prev_trading_day": "2026-04-02"},
                "HK": {"is_trading_day": False, "prev_trading_day": "2026-04-02"},
                "US": {"is_trading_day": False, "prev_trading_day": "2026-04-02"},
            }
        }

        result = ledger.get_trading_period()

        self.assertEqual(result["period"], "cn_market")
        self.assertEqual(result["date"], "2026-04-03")
        self.assertEqual(result["show_markets"], ["CN"])
        self.assertEqual(
            result["market_dates"],
            {"CN": "2026-04-03", "HK": "2026-04-02", "US": "2026-04-02", "FUND": "2026-04-02"},
        )

    @patch("ledger.query_trading_calendar")
    @patch("ledger.get_beijing_time")
    def test_cn_session_holiday_returns_non_trading(self, mock_now, mock_calendar):
        mock_now.return_value = datetime(2026, 10, 2, 14, 0, 0)
        mock_calendar.return_value = {
            "markets": {
                "CN": {"is_trading_day": False, "prev_trading_day": "2026-09-30"},
                "HK": {"is_trading_day": False, "prev_trading_day": "2026-09-30"},
                "US": {"is_trading_day": True, "prev_trading_day": "2026-10-01"},
            }
        }

        result = ledger.get_trading_period()

        self.assertEqual(result["period"], "non_trading")
        self.assertEqual(result["date"], "2026-10-01")
        # 休市守门：10-02 与前一天 10-01 A股/港股都不是交易日 → 整段不展示；
        # 只剩当天有交易日的 US（其它市场无新交易日，不能重放 09-30 的旧行情）
        self.assertEqual(result["show_markets"], ["US"])
        self.assertEqual(
            result["market_dates"],
            {"CN": "2026-09-30", "HK": "2026-09-30", "US": "2026-10-01", "FUND": "2026-09-30"},
        )

    @patch("ledger.query_trading_calendar")
    @patch("ledger.get_beijing_time")
    def test_us_session_uses_realtime_status_when_us_open(self, mock_now, mock_calendar):
        mock_now.return_value = datetime(2026, 4, 2, 22, 0, 0)
        mock_calendar.return_value = {
            "markets": {
                "CN": {"is_trading_day": True, "prev_trading_day": "2026-04-01"},
                "HK": {"is_trading_day": True, "prev_trading_day": "2026-04-01"},
                "US": {"is_trading_day": True, "prev_trading_day": "2026-04-01"},
            }
        }

        result = ledger.get_trading_period()

        self.assertEqual(result["period"], "us_market")
        self.assertEqual(result["date"], "2026-04-02")
        self.assertEqual(result["us_status"], "（实时）")
        self.assertEqual(result["show_markets"], ["CN", "HK", "US", "FUND"])
        self.assertEqual(
            result["market_dates"],
            {"CN": "2026-04-02", "HK": "2026-04-02", "US": "2026-04-02", "FUND": "2026-04-02"},
        )

    @patch("ledger.query_trading_calendar")
    @patch("ledger.get_beijing_time")
    def test_us_session_uses_overnight_status_when_us_closed(self, mock_now, mock_calendar):
        mock_now.return_value = datetime(2026, 4, 3, 22, 0, 0)
        mock_calendar.return_value = {
            "markets": {
                "CN": {"is_trading_day": True, "prev_trading_day": "2026-04-02"},
                "HK": {"is_trading_day": True, "prev_trading_day": "2026-04-02"},
                "US": {"is_trading_day": False, "prev_trading_day": "2026-04-02"},
            }
        }

        result = ledger.get_trading_period()

        self.assertEqual(result["period"], "us_market")
        self.assertEqual(result["date"], "2026-04-03")
        self.assertEqual(result["us_status"], "（隔夜）")
        self.assertEqual(
            result["market_dates"],
            {"CN": "2026-04-03", "HK": "2026-04-03", "US": "2026-04-02", "FUND": "2026-04-03"},
        )

    def test_build_trading_period_market_dates_semantics(self):
        now = datetime(2026, 4, 7, 8, 30, 0)
        calendar = {
            "markets": {
                "CN": {"is_trading_day": True, "prev_trading_day": "2026-04-03"},
                "HK": {"is_trading_day": True, "prev_trading_day": "2026-04-03"},
                "US": {"is_trading_day": True, "prev_trading_day": "2026-04-06"},
            }
        }

        result = ledger.build_trading_period(now, calendar)

        self.assertEqual(result["date"], "2026-04-06")
        self.assertEqual(result["market_dates"]["CN"], "2026-04-03")
        self.assertEqual(result["market_dates"]["US"], "2026-04-06")

    def test_build_stock_entry_success(self):
        holding = {"证券名称": "测试股票", "持仓数量": 100, "成本价": 8}
        quote = {"Current": 11, "PrevClose": 10}

        result = ledger.build_stock_entry(holding, quote)

        self.assertEqual(result["name"], "测试股票")
        self.assertEqual(result["today_pnl"], 100.0)
        self.assertAlmostEqual(result["today_pct"], 10.0)
        self.assertAlmostEqual(result["total_pct"], 37.5)
        self.assertEqual(result["comment"], "大涨")

    def test_build_stock_entry_error(self):
        holding = {"证券名称": "测试股票", "持仓数量": 100, "成本价": 8}
        quote = {"error": "获取超时"}

        result = ledger.build_stock_entry(holding, quote)

        self.assertEqual(result["today_pnl"], 0.0)
        self.assertEqual(result["comment"], "获取超时")

    def test_build_stock_entry_negative_cost_uses_shared_rule(self):
        holding = {"证券名称": "测试股票", "持仓数量": 100, "成本价": -5}
        quote = {"Current": 11, "PrevClose": 10}

        result = ledger.build_stock_entry(holding, quote)

        self.assertAlmostEqual(result["total_pct"], 320.0)

    def test_build_stock_entry_zero_cost_uses_shared_rule(self):
        holding = {"证券名称": "测试股票", "持仓数量": 100, "成本价": 0}
        quote = {"Current": 11, "PrevClose": 10}

        result = ledger.build_stock_entry(holding, quote)

        self.assertAlmostEqual(result["total_pct"], 100.0)

    def test_build_comment_large_gain(self):
        self.assertEqual(ledger.build_comment(5.0), "大涨")

    def test_build_comment_gain(self):
        self.assertEqual(ledger.build_comment(2.5), "上涨")

    def test_build_comment_flat(self):
        self.assertEqual(ledger.build_comment(0.3), "横盘")

    def test_build_comment_loss(self):
        self.assertEqual(ledger.build_comment(-3.0), "下跌")

    def test_build_comment_large_loss(self):
        self.assertEqual(ledger.build_comment(-5.0), "大跌")


class TestProcessLedger(unittest.TestCase):

    @patch("ledger.batch_get_quotes")
    @patch("ledger.get_trading_period")
    @patch("ledger.load_portfolio")
    @patch("ledger.get_exchange_rates")
    def test_process_ledger_json_output(self, mock_rates, mock_portfolio, mock_period, mock_quotes):
        mock_rates.return_value = {"HKD_TO_CNY": 0.9, "USD_TO_CNY": 7.0}
        mock_portfolio.return_value = {
            "holdings": [
                {"证券代码": "600001", "证券名称": "A股一", "持仓数量": 100, "成本价": 8, "market": "CN"},
                {"证券代码": "00700", "证券名称": "港股一", "持仓数量": 10, "成本价": 15, "market": "HK"},
                {"证券代码": "AAPL", "证券名称": "美股一", "持仓数量": 5, "成本价": 100, "market": "US"},
            ]
        }
        mock_period.return_value = {
            "date": "2026-04-03",
            "label": "A股交易时段",
            "market_dates": {"CN": "2026-04-03", "HK": "2026-04-02", "US": "2026-04-02", "FUND": "2026-04-02"},
            "show_markets": ["CN", "HK"],
            "us_status": "（隔夜）",
        }
        mock_quotes.return_value = {
            "600001": {"Symbol": "600001", "Current": 11, "PrevClose": 10},
            "00700": {"Symbol": "00700", "Current": 22, "PrevClose": 20},
        }

        buffer = StringIO()
        with patch("sys.stdout", buffer):
            ledger.process_ledger("dummy.json", output_json=True)

        result = json.loads(buffer.getvalue())
        self.assertEqual(result["summary"]["date"], "2026-04-03")
        self.assertEqual(result["summary"]["period"], "A股交易时段")
        self.assertEqual(result["summary"]["total_pnl_cny"], 100.0)
        self.assertEqual(result["summary"]["market_dates"]["CN"], "2026-04-03")
        self.assertEqual(set(result["markets"].keys()), {"CN", "HK"})
        self.assertEqual(result["markets"]["CN"]["pnl"], 100.0)
        self.assertEqual(result["markets"]["CN"]["date"], "2026-04-03")
        self.assertEqual(result["markets"]["CN"]["holdings"][0]["comment"], "大涨")
        self.assertEqual(result["markets"]["HK"]["pnl"], 20.0)
        self.assertEqual(result["markets"]["HK"]["pnl_cny"], 18.0)
        self.assertEqual(result["markets"]["HK"]["date"], "2026-04-02")
        # 港股今天没开盘（取数日 04-02 != 报告主日期 04-03）→ 明细保留但不计入当日合计
        self.assertEqual(
            result["markets"]["HK"]["status"],
            "（数据截至 2026-04-02·休市中，未计入当日盈亏）",
        )
        self.assertEqual(result["markets"]["HK"]["holdings"][0]["comment"], "大涨")
        self.assertEqual(result["markets"]["HK"]["holdings"][0]["name"], "港股一")

    @patch("ledger.batch_get_quotes")
    @patch("ledger.get_trading_period")
    @patch("ledger.load_portfolio")
    @patch("ledger.get_exchange_rates")
    def test_process_ledger_keeps_holdings_sorted(self, mock_rates, mock_portfolio, mock_period, mock_quotes):
        mock_rates.return_value = {"HKD_TO_CNY": 0.9, "USD_TO_CNY": 7.0}
        mock_portfolio.return_value = {
            "holdings": [
                {"证券代码": "600001", "证券名称": "A股高收益", "持仓数量": 100, "成本价": 8, "market": "CN"},
                {"证券代码": "600002", "证券名称": "A股低收益", "持仓数量": 100, "成本价": 8, "market": "CN"},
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
            "600001": {"Symbol": "600001", "Current": 12, "PrevClose": 10},
            "600002": {"Symbol": "600002", "Current": 10.5, "PrevClose": 10},
        }

        buffer = StringIO()
        with patch("sys.stdout", buffer):
            ledger.process_ledger("dummy.json", output_json=True)

        result = json.loads(buffer.getvalue())
        holdings = result["markets"]["CN"]["holdings"]
        self.assertEqual(holdings[0]["name"], "A股高收益")
        self.assertEqual(holdings[1]["name"], "A股低收益")

    @patch("ledger.batch_get_quotes")
    @patch("ledger.get_trading_period")
    @patch("ledger.load_portfolio")
    @patch("ledger.get_exchange_rates")
    def test_process_ledger_markdown_output_contains_error_comment(self, mock_rates, mock_portfolio, mock_period, mock_quotes):
        mock_rates.return_value = {"HKD_TO_CNY": 0.9, "USD_TO_CNY": 7.0}
        mock_portfolio.return_value = {
            "holdings": [
                {"证券代码": "600001", "证券名称": "A股一", "持仓数量": 100, "成本价": 8, "market": "CN"}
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
            "600001": {"error": "获取超时"}
        }

        buffer = StringIO()
        with patch("sys.stdout", buffer):
            ledger.process_ledger("dummy.json", output_json=False)

        output = buffer.getvalue()
        self.assertIn("## 2026-04-03 全市场总盈亏 0.0 元 (A股交易时段)", output)
        self.assertIn("## A股对账单", output)
        self.assertIn("获取超时", output)

    @patch("ledger.batch_get_quotes")
    @patch("ledger.get_trading_period")
    @patch("ledger.load_portfolio")
    @patch("ledger.get_exchange_rates")
    def test_process_ledger_markdown_output_contains_auto_comments(self, mock_rates, mock_portfolio, mock_period, mock_quotes):
        mock_rates.return_value = {"HKD_TO_CNY": 0.9, "USD_TO_CNY": 7.0}
        mock_portfolio.return_value = {
            "holdings": [
                {"证券代码": "600001", "证券名称": "上涨股", "持仓数量": 100, "成本价": 8, "market": "CN"},
                {"证券代码": "600002", "证券名称": "横盘股", "持仓数量": 100, "成本价": 8, "market": "CN"},
                {"证券代码": "600003", "证券名称": "下跌股", "持仓数量": 100, "成本价": 8, "market": "CN"},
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
            "600001": {"Current": 10.3, "PrevClose": 10},
            "600002": {"Current": 10.02, "PrevClose": 10},
            "600003": {"Current": 9.6, "PrevClose": 10},
        }

        buffer = StringIO()
        with patch("sys.stdout", buffer):
            ledger.process_ledger("dummy.json", output_json=False)

        output = buffer.getvalue()
        self.assertIn("上涨", output)
        self.assertIn("横盘", output)
        self.assertIn("下跌", output)


if __name__ == "__main__":
    unittest.main()
