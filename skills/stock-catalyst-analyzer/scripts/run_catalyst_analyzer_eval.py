#!/usr/bin/env python3
"""
run_catalyst_analyzer_eval.py

技能自动化回归评测套件。包含离线 mock 新闻数据的测试用例，
用于确保在无网络或脱网环境下，去水会诊核心逻辑能 100% 成功运行并输出符合契约的结构。
"""

import sys
import os
import unittest
from unittest.mock import patch

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

import catalyst_analyzer

class TestCatalystAnalyzer(unittest.TestCase):

    def test_format_price_range_falls_back_cleanly(self):
        # 验证去水本地备用结果的契约格式
        fallback = catalyst_analyzer.get_offline_fallback_result()
        self.assertIsNotNone(fallback)
        self.assertIn("summary", fallback)
        self.assertIn("catalysts", fallback)
        
        summary = fallback["summary"]
        self.assertIn("sentiment_bias", summary)
        self.assertIn("valid_catalysts_count", summary)
        
        catalysts = fallback["catalysts"]
        self.assertTrue(len(catalysts) > 0)
        for cat in catalysts:
            self.assertIn("title", cat)
            self.assertIn("category", cat)
            self.assertIn("impact_level", cat)
            self.assertIn("timeline", cat)
            self.assertIn("dewatered_fact", cat)
            self.assertNotIn("有望迎来", cat["dewatered_fact"]) # 验证去除吹捧词

    def test_build_catalyst_html_widget(self):
        # 验证 HTML 渲染包含极客感的科技勋章
        fallback = catalyst_analyzer.get_offline_fallback_result()
        html = catalyst_analyzer.build_catalyst_html_widget(fallback)
        
        self.assertIsNotNone(html)
        self.assertIn("重大催化异动拼图与去水审计", html)
        self.assertIn("BULLISH", html)
        self.assertIn("多头催化", html)
        self.assertIn("EVENT #01", html)

    @patch("catalyst_analyzer.fetch_eastmoney_news")
    @patch("catalyst_analyzer.call_llm_de_water")
    def test_analyze_catalysts_end_to_end(self, mock_llm, mock_news):
        # 模拟全网舆情异动分析
        mock_news.return_value = [{"title": "测试新闻"}]
        mock_llm.return_value = catalyst_analyzer.get_offline_fallback_result()
        
        result = catalyst_analyzer.analyze_catalysts({
            "symbol": "002050",
            "name": "三花智控"
        })
        
        self.assertIsNotNone(result)
        self.assertIn("json", result)
        self.assertIn("html_widget", result)
        mock_news.assert_called_once_with("三花智控", "002050")
        mock_llm.assert_called_once()

if __name__ == "__main__":
    print("🧪 启动 stock-catalyst-analyzer 自动化回归评测...")
    unittest.main()
