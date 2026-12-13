#!/usr/bin/env python3

import json
import os
import sys
import tempfile
import unittest
from io import StringIO
from unittest.mock import patch

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

import generate_report
import workflow_example


class TestWorkflowExample(unittest.TestCase):
    @patch("workflow_example.fetch_kline_dataframe")
    def test_fetch_kline_data_uses_core_service(self, mock_fetch_kline_dataframe):
        mock_fetch_kline_dataframe.return_value = pd.DataFrame(
            [
                {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0}
            ]
        )

        result = workflow_example.fetch_kline_data("600519", limit=120)

        self.assertIn("kline_data_path", result)
        mock_fetch_kline_dataframe.assert_called_once_with("600519", market="AUTO", period="day", limit=120)
        self.assertTrue(os.path.exists(result["kline_data_path"]))
        with open(result["kline_data_path"], "r", encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data[0]["Date"], "2024-01-01")


class TestGenerateReport(unittest.TestCase):
    @patch("generate_report.core_load_kline_from_file")
    def test_generate_report_html_uses_core_loader(self, mock_load_kline):
        mock_load_kline.return_value = [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0}
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            template_path = os.path.join(temp_dir, "template.html")
            output_path = os.path.join(temp_dir, "report.html")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write(
                    "<html><body>"
                    "__REPORT_SYMBOL__"
                    "__REPORT_NAME__"
                    "__REPORT_TECHNICAL_ANALYSIS__"
                    "__KLINE_DATA_JSON__"
                    "</body></html>"
                )

            ok = generate_report.generate_report_html(
                {
                    "symbol": "600519",
                    "name": "贵州茅台",
                    "kline_json_path": "dummy.json",
                    "template_path": template_path,
                    "output_path": output_path,
                    "allow_incomplete_analysis": True,
                    "analysis_data": {"technical_analysis": "趋势向上"},
                },
                config_dir=temp_dir,
            )

            self.assertTrue(ok)
            mock_load_kline.assert_called_once()
            with open(output_path, "r", encoding="utf-8") as f:
                html = f.read()
            self.assertIn("600519", html)
            self.assertIn("贵州茅台", html)
            self.assertIn("趋势向上", html)
            self.assertIn("2024-01-01", html)

    @patch("generate_report.core_load_kline_from_file")
    def test_generate_report_bundle_returns_html_and_json_channels(self, mock_load_kline):
        mock_load_kline.return_value = [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0}
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            template_path = os.path.join(temp_dir, "template.html")
            output_path = os.path.join(temp_dir, "report.html")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write(
                    "<html><body>"
                    "__REPORT_SYMBOL__"
                    "__REPORT_NAME__"
                    "__REPORT_TECHNICAL_ANALYSIS__"
                    "__KLINE_DATA_JSON__"
                    "</body></html>"
                )

            result = generate_report.generate_report_bundle(
                {
                    "symbol": "600519",
                    "name": "贵州茅台",
                    "kline_json_path": "dummy.json",
                    "template_path": template_path,
                    "output_path": output_path,
                    "allow_incomplete_analysis": True,
                    "analysis_data": {"technical_analysis": "趋势向上"},
                },
                config_dir=temp_dir,
            )

            self.assertIsNotNone(result)
            self.assertEqual(result["html_path"], output_path)
            self.assertEqual(result["json"]["schema_version"], "1.0")
            self.assertEqual(result["json"]["meta"]["symbol"], "600519")
            self.assertEqual(result["json"]["meta"]["name"], "贵州茅台")
            self.assertEqual(result["json"]["summary"]["kline_row_count"], 1)
            self.assertEqual(result["json"]["summary"]["allow_incomplete_analysis"], True)
            self.assertEqual(result["json"]["artifacts"]["html_report_path"], output_path)
            self.assertTrue(os.path.exists(output_path))

    @patch("generate_report.core_load_kline_from_file")
    def test_main_prints_json_channel_on_success(self, mock_load_kline):
        mock_load_kline.return_value = [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0}
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            template_path = os.path.join(temp_dir, "template.html")
            output_path = os.path.join(temp_dir, "report.html")
            config_path = os.path.join(temp_dir, "config.json")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write(
                    "<html><body>"
                    "__REPORT_SYMBOL__"
                    "__REPORT_NAME__"
                    "__REPORT_TECHNICAL_ANALYSIS__"
                    "__KLINE_DATA_JSON__"
                    "</body></html>"
                )
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "symbol": "600519",
                        "name": "贵州茅台",
                        "kline_json_path": "dummy.json",
                        "template_path": template_path,
                        "output_path": output_path,
                        "allow_incomplete_analysis": True,
                        "analysis_data": {"technical_analysis": "趋势向上"},
                    },
                    f,
                    ensure_ascii=False,
                )

            buffer = StringIO()
            with patch("sys.stdout", buffer):
                exit_code = generate_report.main([config_path])

            output = buffer.getvalue()
            self.assertEqual(exit_code, 0)
            self.assertIn("✅ 报告生成成功", output)
            self.assertIn("## JSON", output)
            self.assertIn('"schema_version": "1.0"', output)
            self.assertIn('"html_report_path"', output)

    @patch("generate_report.core_load_kline_from_file")
    def test_main_supports_json_only_output(self, mock_load_kline):
        mock_load_kline.return_value = [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0}
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            template_path = os.path.join(temp_dir, "template.html")
            output_path = os.path.join(temp_dir, "report.html")
            config_path = os.path.join(temp_dir, "config.json")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write("<html><body>__REPORT_SYMBOL____KLINE_DATA_JSON__</body></html>")
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "symbol": "600519",
                        "name": "贵州茅台",
                        "kline_json_path": "dummy.json",
                        "template_path": template_path,
                        "output_path": output_path,
                        "allow_incomplete_analysis": True,
                        "analysis_data": {"technical_analysis": "趋势向上"},
                    },
                    f,
                    ensure_ascii=False,
                )

            buffer = StringIO()
            with patch("sys.stdout", buffer):
                exit_code = generate_report.main([config_path, "--json-only"])

            output = buffer.getvalue()
            self.assertEqual(exit_code, 0)
            self.assertIn("## JSON", output)
            self.assertIn('"schema_version": "1.0"', output)
            self.assertNotIn("✅ 报告生成成功", output)

    @patch("generate_report.core_load_kline_from_file")
    def test_main_supports_html_only_output(self, mock_load_kline):
        mock_load_kline.return_value = [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0}
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            template_path = os.path.join(temp_dir, "template.html")
            output_path = os.path.join(temp_dir, "report.html")
            config_path = os.path.join(temp_dir, "config.json")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write("<html><body>__REPORT_SYMBOL____KLINE_DATA_JSON__</body></html>")
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "symbol": "600519",
                        "name": "贵州茅台",
                        "kline_json_path": "dummy.json",
                        "template_path": template_path,
                        "output_path": output_path,
                        "allow_incomplete_analysis": True,
                        "analysis_data": {"technical_analysis": "趋势向上"},
                    },
                    f,
                    ensure_ascii=False,
                )

            buffer = StringIO()
            with patch("sys.stdout", buffer):
                exit_code = generate_report.main([config_path, "--html-only"])

            output = buffer.getvalue()
            self.assertEqual(exit_code, 0)
            self.assertIn("✅ 报告生成成功", output)
            self.assertNotIn("## JSON", output)
            self.assertTrue(os.path.exists(output_path))

    @patch("generate_report.core_load_kline_from_file")
    def test_technical_strategy_integration(self, mock_load_kline):
        mock_load_kline.return_value = [
            {"Date": "2024-01-01", "Open": 10.0, "Close": 11.0, "High": 12.0, "Low": 9.0, "Volume": 1000.0}
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            template_path = os.path.join(temp_dir, "template.html")
            output_path = os.path.join(temp_dir, "report.html")
            with open(template_path, "w", encoding="utf-8") as f:
                f.write(
                    "<html><body>"
                    "__PORTFOLIO_ADVICE_WIDGET__"
                    "__REPORT_RECOMMENDATION__"
                    "__REPORT_ENTRY_PRICE__"
                    "__REPORT_TARGET_PRICE__"
                    "__REPORT_STOP_LOSS__"
                    "__TECHNICAL_STRATEGY_DECISION_WIDGET__"
                    "__REPORT_NEWS_ITEMS__"
                    "__REPORT_SUMMARY_LOGIC__"
                    "</body></html>"
                )

            # Test 1: Active technical strategy overrides values
            result = generate_report.generate_report_bundle(
                {
                    "symbol": "600519",
                    "name": "贵州茅台",
                    "kline_json_path": "dummy.json",
                    "template_path": template_path,
                    "output_path": output_path,
                    "allow_incomplete_analysis": True,
                    "analysis_data": {
                        "recommendation": "持有",
                        "target_price": "20.0",
                        "stop_loss": "15.0",
                        "summary_logic": "买入逻辑",
                        "technical_strategy": {
                            "meta": {
                                "symbol": "600519",
                                "records": 120,
                                "templates": ["strategy-520-pullback"]
                            },
                            "summary": {
                                "decision": "buy",
                                "matched_count": 1,
                                "entry_range": [18.0, 18.5],
                                "stop_loss_range": [16.0, 16.5],
                                "target_range": [22.0, 23.0],
                                "risk_reward": 2.2
                            },
                            "matches": [
                                {
                                    "template": "strategy-520-pullback",
                                    "matched": True,
                                    "bias": "buy",
                                    "reason": "均线回踩"
                                }
                            ]
                        },
                        "catalyst_analysis": {
                            "summary": {
                                "sentiment_bias": "Positive",
                                "valid_catalysts_count": 1
                            },
                            "catalysts": [
                                {
                                    "title": "墨西哥产品投产",
                                    "category": "Tech",
                                    "impact_level": "High-Positive",
                                    "timeline": "Medium-Term",
                                    "dewatered_fact": "墨西哥基地开始小批量试产"
                                }
                            ]
                        }
                    },
                },
                config_dir=temp_dir,
            )

            self.assertIsNotNone(result)
            with open(output_path, "r", encoding="utf-8") as f:
                html_content = f.read()

            self.assertIn("建议买入 (Buy)", html_content)
            self.assertIn("18.00 - 18.50 元", html_content)
            self.assertIn("22.00 - 23.00 元", html_content)
            self.assertIn("16.00 - 16.50 元", html_content)
            self.assertIn("QUANT ENGINE", html_content)
            self.assertIn("MA5-20均线回踩策略", html_content)
            self.assertIn("均线回踩", html_content)
            self.assertIn("买入逻辑", html_content)
            self.assertIn("我的持仓实战会诊", html_content)
            self.assertIn("当前未持仓", html_content)
            self.assertIn("重大催化异动拼图与去水审计", html_content)
            self.assertIn("墨西哥产品投产", html_content)

            # Test 2: ST exploded override forces high-risk avoidance
            result_st = generate_report.generate_report_bundle(
                {
                    "symbol": "600519",
                    "name": "贵州茅台",
                    "kline_json_path": "dummy.json",
                    "template_path": template_path,
                    "output_path": output_path,
                    "allow_incomplete_analysis": True,
                    "analysis_data": {
                        "recommendation": "持有",
                        "target_price": "20.0",
                        "stop_loss": "15.0",
                        "summary_logic": "买入逻辑",
                        "fundamental_diagnosis": {
                            "is_exploded": True,
                            "warnings": ["被证监会立案调查"]
                        },
                        "technical_strategy": {
                            "summary": {
                                "decision": "buy",
                                "target_range": [22.0, 23.0],
                                "stop_loss_range": [16.0, 16.5]
                            }
                        }
                    },
                },
                config_dir=temp_dir,
            )
            with open(output_path, "r", encoding="utf-8") as f:
                html_content_st = f.read()
            self.assertIn("高危绝对回避 (ST警告)", html_content_st)
            self.assertIn("不建议介入", html_content_st)
            self.assertIn("不建议介入 / 避险", html_content_st)
            self.assertIn("立即离场 / 清仓", html_content_st)
            self.assertIn("一票否决", html_content_st)
            self.assertIn("我的持仓实战会诊", html_content_st)

    def test_main_rejects_json_only_and_html_only_together(self):
        with self.assertRaises(SystemExit) as exc_info:
            generate_report.main(["config.json", "--json-only", "--html-only"])

        self.assertEqual(exc_info.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
