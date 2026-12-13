#!/usr/bin/env python3

import os
import sys
import unittest
from io import StringIO
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import daily_review


class TestDailyReview(unittest.TestCase):
    def test_get_default_portfolio_path_points_to_workspace_investor(self):
        path = daily_review.get_default_portfolio_path()

        self.assertTrue(path.endswith("invest/portfolio.json"))

    @patch("daily_review.os.path.exists", return_value=True)
    @patch("daily_review.load_portfolio")
    @patch("daily_review.build_ledger_data")
    def test_fetch_portfolio_data_uses_real_default_path(self, mock_build_ledger_data, mock_load_portfolio, mock_exists):
        mock_load_portfolio.return_value = {"holdings": []}
        mock_build_ledger_data.return_value = {"summary": {"total_pnl_cny": 0.0}, "markets": {}}

        _, _, source_label = daily_review.fetch_portfolio_data()

        self.assertTrue(source_label.endswith("invest/portfolio.json"))


    @patch("daily_review.os.path.exists", return_value=True)
    @patch("daily_review.get_default_portfolio_path", return_value="dummy.json")
    @patch("daily_review.load_portfolio")
    @patch("daily_review.build_ledger_data")
    def test_fetch_portfolio_data_uses_ledger_output(self, mock_build_ledger_data, mock_load_portfolio, mock_portfolio_path, mock_exists):
        mock_load_portfolio.return_value = {
            "holdings": [
                {"symbol": "600519", "name": "贵州茅台", "cost": 1000, "shares": 1, "market": "CN"},
                {"symbol": "AAPL", "name": "苹果", "cost": 100, "shares": 1, "market": "US"},
            ]
        }
        mock_build_ledger_data.return_value = {
            "summary": {"total_pnl_cny": 238.0},
            "markets": {
                "CN": {
                    "name": "A股",
                    "unit": "元",
                    "holdings": [
                        {"name": "贵州茅台", "today_pnl": 100.0, "today_pnl_cny": 100.0, "total_pct": 12.5, "market_name": "A股", "unit": "元"}
                    ],
                },
                "US": {
                    "name": "美股",
                    "unit": "美元",
                    "holdings": [
                        {"name": "苹果", "today_pnl": 20.0, "today_pnl_cny": 138.0, "total_pct": 8.0, "market_name": "美股", "unit": "美元"}
                    ],
                },
            },
        }

        ledger_output, df_p, source_label = daily_review.fetch_portfolio_data()

        self.assertEqual(ledger_output["summary"]["total_pnl_cny"], 238.0)
        self.assertEqual(list(df_p["名称"]), ["贵州茅台", "苹果"])
        self.assertEqual(list(df_p["代码"]), ["600519", "AAPL"])
        self.assertEqual(list(df_p["市场代码"]), ["CN", "US"])
        self.assertEqual(list(df_p["今日盈亏(CNY)"]), [100.0, 138.0])
        self.assertEqual(list(df_p["币种"]), ["元", "美元"])
        self.assertEqual(source_label, "dummy.json")

    @patch("daily_review.build_ledger_data_from_portfolio")
    def test_fetch_portfolio_data_supports_json_string(self, mock_build_ledger_data_from_portfolio):
        mock_build_ledger_data_from_portfolio.return_value = {
            "summary": {"total_pnl_cny": 138.0},
            "markets": {
                "US": {
                    "name": "美股",
                    "unit": "美元",
                    "holdings": [
                        {"name": "苹果", "today_pnl": 20.0, "today_pnl_cny": 138.0, "total_pct": 8.0, "market_name": "美股", "unit": "美元"}
                    ],
                }
            },
        }

        portfolio_json = '[{"symbol":"AAPL","name":"苹果","cost":100,"shares":1,"market":"US"}]'
        _, df_p, source_label = daily_review.fetch_portfolio_data(portfolio_input=portfolio_json)

        self.assertEqual(list(df_p["名称"]), ["苹果"])
        self.assertEqual(list(df_p["代码"]), ["AAPL"])
        self.assertEqual(list(df_p["市场代码"]), ["US"])
        self.assertEqual(source_label, "CLI JSON 字符串")
        mock_build_ledger_data_from_portfolio.assert_called_once()

    def test_detect_technical_signals_detects_multiple_anomalies(self):
        indicator_df = daily_review.pd.DataFrame(
            [
                {"Close": 9.8, "MA5": 9.7, "MA20": 10.0, "MACD": -0.2, "Trend": "向下(持币)", "UP": 10.6, "DN": 9.3, "RSI6": 18.0, "J": -5.0},
                {"Close": 10.8, "MA5": 10.2, "MA20": 10.0, "MACD": 0.3, "Trend": "向上(持股)", "UP": 10.5, "DN": 9.4, "RSI6": 28.0, "J": 105.0},
            ]
        )

        signals = daily_review.detect_technical_signals(indicator_df)

        titles = [item["title"] for item in signals]
        self.assertIn("上穿 MA20", titles)
        self.assertIn("MA 金叉", titles)
        self.assertIn("MACD 翻红", titles)
        self.assertIn("SAR 转多", titles)
        self.assertIn("突破上轨", titles)
        self.assertIn("RSI 脱离超卖", titles)
        self.assertTrue(any(item["bias"] == "bullish" for item in signals))

    def test_summarize_technical_signals_returns_bull_and_bear_summary(self):
        summaries = daily_review.summarize_technical_signals(
            [
                {"名称": "苹果", "代码": "AAPL", "得分": 5, "多头得分": 5, "空头得分": 0, "信号": []},
                {"名称": "特斯拉", "代码": "TSLA", "得分": 4, "多头得分": 0, "空头得分": 4, "信号": []},
            ]
        )

        self.assertIn("今日最强转多：苹果（AAPL）", summaries[0])
        self.assertIn("今日最弱转空：特斯拉（TSLA）", summaries[1])

    def test_build_signal_commentary_outputs_concise_research_sentence(self):
        commentary = daily_review.build_signal_commentary(
            {
                "多头得分": 5,
                "空头得分": 0,
                "信号": [
                    {"title": "MA 金叉", "message": "", "score": 3, "bias": "bullish"},
                    {"title": "突破上轨", "message": "", "score": 2, "bias": "bullish"},
                ],
            }
        )

        self.assertEqual(commentary, "趋势转强，短线偏热，适合观察回踩确认。")

    @patch("daily_review.fetch_top_sectors", return_value=[{"name": "AI", "pct": 5.21}])
    @patch("daily_review.fetch_market_sentiment", return_value={"up": 3000, "down": 1800, "flat": 120, "amount": 12345.67})
    @patch("daily_review.colorful_print")
    @patch("daily_review.fetch_market_indices")
    @patch("daily_review.fetch_portfolio_technical_signals")
    @patch("daily_review.fetch_portfolio_data")
    def test_main_renders_grouped_ledger_holdings_and_json_channel(self, mock_fetch_portfolio_data, mock_fetch_portfolio_technical_signals, mock_fetch_market_indices, mock_colorful_print, mock_sentiment, mock_sectors):
        mock_fetch_market_indices.return_value = daily_review.pd.DataFrame(
            [{"市场": "A股", "指数名称": "上证指数", "最新价": 3300.0, "涨跌幅(%)": 1.0, "涨跌额": 33.0, "更新时间": "15:00"}]
        )
        mock_fetch_portfolio_technical_signals.return_value = [
            {
                "名称": "苹果",
                "代码": "AAPL",
                "市场": "美股",
                "信号": [{"title": "MACD 翻红", "message": "MACD 柱由负转正，动能回暖", "score": 2}],
                "得分": 2,
                "多头得分": 2,
                "空头得分": 0,
            },
            {
                "名称": "贵州茅台",
                "代码": "600519",
                "市场": "A股",
                "信号": [{"title": "MA 死叉", "message": "MA5 下穿 MA20，短线形成死叉", "score": 3}],
                "得分": 3,
                "多头得分": 0,
                "空头得分": 3,
            }
        ]
        mock_fetch_portfolio_data.return_value = (
            {
                "summary": {"total_pnl_cny": 238.0},
                "markets": {
                    "CN": {
                        "name": "A股",
                        "date": "2026-04-03",
                        "status": "",
                        "holdings": [
                            {"name": "贵州茅台", "today_pnl": 100.0, "today_pnl_cny": 100.0, "total_pct": 12.5, "unit": "元"}
                        ],
                    },
                    "US": {
                        "name": "美股",
                        "date": "2026-04-03",
                        "status": "（实时）",
                        "holdings": [
                            {"name": "苹果", "today_pnl": 20.0, "today_pnl_cny": 138.0, "total_pct": 8.0, "unit": "美元"}
                        ],
                    },
                },
            },
            daily_review.pd.DataFrame(
                [
                    {"名称": "苹果", "代码": "AAPL", "市场代码": "US", "市场": "美股", "今日盈亏": 20.0, "今日盈亏(CNY)": 138.0, "累计盈亏率": 8.0, "币种": "美元"},
                    {"名称": "贵州茅台", "代码": "600519", "市场代码": "CN", "市场": "A股", "今日盈亏": 100.0, "今日盈亏(CNY)": 100.0, "累计盈亏率": 12.5, "币种": "元"},
                ]
            ),
            "dummy.json",
        )

        buffer = StringIO()
        with patch("sys.stdout", buffer):
            daily_review.main(["--tech-top-n", "1"])

        output = buffer.getvalue()
        terminal_output, json_output = output.split("## JSON", 1)
        self.assertIn("📄 全量持仓对账单", output)
        self.assertIn("A股 2026-04-03", output)
        self.assertIn("美股 2026-04-03 （实时）", output)
        self.assertIn("苹果", output)
        self.assertIn("138.00 元", output)
        self.assertIn("贵州茅台", output)
        self.assertIn("238.00 元", output)
        self.assertIn("🧭 持仓技术面异动", output)
        self.assertIn("仅展示前 1 个异动最明显的持仓", output)
        self.assertIn("今日最强转多：苹果（AAPL）", output)
        self.assertIn("今日最弱转空：贵州茅台（600519）", output)
        self.assertIn("MACD 翻红", output)
        self.assertIn("结论：多头信号占优，可继续跟踪动能延续性。", output)
        self.assertNotIn("MA 死叉", terminal_output)
        self.assertIn("🧾 执行状态摘要", output)
        self.assertIn("持仓深度分析", output)
        self.assertIn("持仓技术面异动", output)
        self.assertIn("来源 dummy.json", output)
        self.assertIn("## JSON", output)
        self.assertIn('"schema_version": "1.0"', output)
        self.assertIn('"portfolio_source": "dummy.json"', output)
        self.assertIn('"technical_signals"', output)
        self.assertIn("MA 死叉", json_output)
        mock_colorful_print.assert_called_once()

    @patch("daily_review.fetch_top_sectors", return_value=[])
    @patch("daily_review.fetch_market_sentiment", return_value={"up": 1, "down": 1, "flat": 0, "amount": 1.0})
    @patch("daily_review.colorful_print")
    @patch("daily_review.fetch_market_indices")
    @patch("daily_review.fetch_portfolio_data", side_effect=FileNotFoundError("未找到默认持仓文件: /tmp/missing.json"))
    def test_main_marks_default_portfolio_missing_as_degraded(self, mock_fetch_portfolio_data, mock_fetch_market_indices, mock_colorful_print, mock_sentiment, mock_sectors):
        mock_fetch_market_indices.return_value = daily_review.pd.DataFrame()

        buffer = StringIO()
        with patch("sys.stdout", buffer):
            statuses = daily_review.main([])

        output = buffer.getvalue()
        self.assertIn("未找到默认持仓文件", output)
        self.assertIn("🧾 执行状态摘要", output)
        self.assertIn("持仓深度分析", output)
        self.assertTrue(any(item["module"] == "持仓技术面异动" and item["state"] == "降级" for item in statuses))
        self.assertTrue(any(item["module"] == "持仓深度分析" and item["state"] == "降级" for item in statuses))

    def test_build_report_payload_returns_standard_json_contract(self):
        payload = daily_review.build_report_payload(
            portfolio_source="dummy.json",
            indices=daily_review.pd.DataFrame([{"市场": "A股", "指数名称": "上证指数", "最新价": 3300.0}]),
            market_sentiment={"up": 3000, "down": 1800, "flat": 120, "amount": 12345.67},
            sectors=[{"name": "AI", "pct": 5.21}],
            ledger_output={"summary": {"total_pnl_cny": 238.0}, "markets": {}},
            portfolio_df=daily_review.pd.DataFrame([{"名称": "苹果", "代码": "AAPL", "今日盈亏(CNY)": 138.0}]),
            technical_signals=[{"名称": "苹果", "代码": "AAPL", "得分": 2, "多头得分": 2, "空头得分": 0, "信号": []}],
            technical_summaries=["今日最强转多：苹果（AAPL），多头信号 2 分"],
            statuses=[{"module": "指数温度计", "state": "成功", "message": "ok"}],
        )

        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["meta"]["portfolio_source"], "dummy.json")
        self.assertEqual(payload["summary"]["total_pnl_cny"], 238.0)
        self.assertEqual(payload["market_sentiment"]["up"], 3000)
        self.assertEqual(payload["portfolio_records"][0]["名称"], "苹果")
        self.assertEqual(payload["technical_signals"][0]["名称"], "苹果")

    @patch("daily_review.fetch_top_sectors", return_value=[{"name": "AI", "pct": 5.21}])
    @patch("daily_review.fetch_market_sentiment", return_value={"up": 3000, "down": 1800, "flat": 120, "amount": 12345.67})
    @patch("daily_review.colorful_print")
    @patch("daily_review.fetch_market_indices")
    @patch("daily_review.fetch_portfolio_technical_signals", return_value=[])
    @patch("daily_review.fetch_portfolio_data")
    def test_main_supports_json_only_output(self, mock_fetch_portfolio_data, mock_fetch_portfolio_technical_signals, mock_fetch_market_indices, mock_colorful_print, mock_sentiment, mock_sectors):
        mock_fetch_market_indices.return_value = daily_review.pd.DataFrame()
        mock_fetch_portfolio_data.return_value = (
            {"summary": {"total_pnl_cny": 0.0}, "markets": {}},
            daily_review.pd.DataFrame(),
            "dummy.json",
        )

        buffer = StringIO()
        with patch("sys.stdout", buffer):
            daily_review.main(["--json-only"])

        output = buffer.getvalue()
        self.assertIn("## JSON", output)
        self.assertIn('"schema_version": "1.0"', output)
        self.assertNotIn("📈 今日深度复盘报告", output)
        self.assertNotIn("🧾 执行状态摘要", output)

    @patch("daily_review.fetch_top_sectors", return_value=[{"name": "AI", "pct": 5.21}])
    @patch("daily_review.fetch_market_sentiment", return_value={"up": 3000, "down": 1800, "flat": 120, "amount": 12345.67})
    @patch("daily_review.colorful_print")
    @patch("daily_review.fetch_market_indices")
    @patch("daily_review.fetch_portfolio_technical_signals", return_value=[])
    @patch("daily_review.fetch_portfolio_data")
    def test_main_supports_terminal_only_output(self, mock_fetch_portfolio_data, mock_fetch_portfolio_technical_signals, mock_fetch_market_indices, mock_colorful_print, mock_sentiment, mock_sectors):
        mock_fetch_market_indices.return_value = daily_review.pd.DataFrame()
        mock_fetch_portfolio_data.return_value = (
            {"summary": {"total_pnl_cny": 0.0}, "markets": {}},
            daily_review.pd.DataFrame(),
            "dummy.json",
        )

        buffer = StringIO()
        with patch("sys.stdout", buffer):
            daily_review.main(["--terminal-only"])

        output = buffer.getvalue()
        self.assertIn("📈 今日深度复盘报告", output)
        self.assertIn("🧾 执行状态摘要", output)
        self.assertNotIn("## JSON", output)
        self.assertNotIn('"schema_version": "1.0"', output)

    def test_main_rejects_json_only_and_terminal_only_together(self):
        with self.assertRaises(SystemExit) as exc_info:
            daily_review.main(["--json-only", "--terminal-only"])

        self.assertEqual(exc_info.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
