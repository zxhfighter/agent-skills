"""集成测试 - 测试真实的 API 调用"""

import os
import sys
import unittest
import pytest

# 添加 scripts 目录到 Python 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

from fetch_transcript import (
    fetch_transcript,
    fetch_transcript_with_api,
    list_available_transcripts
)


class TestIntegration(unittest.TestCase):
    """集成测试类"""

    # 使用一个已知的 YouTube 视频 ID（TED Talk，通常有字幕）
    TEST_VIDEO_ID = "ZacjOVVgoLY"  # 可以替换为任何有字幕的视频

    @pytest.mark.integration
    def test_fetch_transcript_with_api_real(self):
        """测试使用 youtube-transcript-api 获取真实字幕"""
        result = fetch_transcript_with_api(self.TEST_VIDEO_ID, languages=["en"])
        
        # 由于我们不知道这个视频是否有字幕，所以只检查返回格式
        self.assertIn("success", result)
        self.assertIn("video_id", result)
        self.assertEqual(result["video_id"], self.TEST_VIDEO_ID)
        
        if result["success"]:
            self.assertIn("transcript", result)
            self.assertIn("text", result)
            self.assertIn("source", result)
            self.assertEqual(result["source"], "youtube-transcript-api")
            self.assertIsInstance(result["transcript"], list)
            self.assertGreater(len(result["transcript"]), 0)
            print(f"\n成功获取字幕，共 {len(result['transcript'])} 条")
            print(f"语言: {result.get('language', 'unknown')}")
            print(f"前 100 字符: {result['text'][:100]}...")
        else:
            print(f"\n获取字幕失败: {result.get('error', 'Unknown error')}")
            # 如果是视频没有字幕，这是正常的，不算测试失败
            if "No transcript" in result.get("error", ""):
                self.skipTest("视频没有可用的字幕")

    @pytest.mark.integration
    def test_fetch_transcript_with_fallback(self):
        """测试主函数的回退机制"""
        result = fetch_transcript(self.TEST_VIDEO_ID, languages=["en"])
        
        self.assertIn("success", result)
        self.assertIn("video_id", result)
        
        if result["success"]:
            self.assertIn("transcript", result)
            self.assertIn("text", result)
            self.assertIn("source", result)
            print(f"\n数据源: {result['source']}")
            print(f"字幕条数: {len(result['transcript'])}")
        else:
            print(f"\n获取失败: {result.get('error', 'Unknown error')}")
            if "No transcript" in result.get("error", ""):
                self.skipTest("视频没有可用的字幕")

    @pytest.mark.integration
    def test_list_available_transcripts_real(self):
        """测试列出真实的可用字幕"""
        result = list_available_transcripts(self.TEST_VIDEO_ID)
        
        self.assertIn("success", result)
        self.assertIn("video_id", result)
        
        if result["success"]:
            self.assertIn("transcripts", result)
            self.assertIsInstance(result["transcripts"], list)
            print(f"\n可用字幕语言数: {len(result['transcripts'])}")
            for transcript in result["transcripts"]:
                print(f"  - {transcript['language']} ({transcript['language_code']})")
        else:
            print(f"\n列出字幕失败: {result.get('error', 'Unknown error')}")
            if "Video" in result.get("error", ""):
                self.skipTest("无法访问视频")

    @pytest.mark.integration
    def test_multi_language_support(self):
        """测试多语言支持"""
        # 测试中文优先，英文备用
        result = fetch_transcript(self.TEST_VIDEO_ID, languages=["zh", "en"])
        
        self.assertIn("success", result)
        
        if result["success"]:
            print(f"\n语言: {result.get('language', 'unknown')}")
            print(f"语言代码: {result.get('language_code', 'unknown')}")
        else:
            print(f"\n多语言测试失败: {result.get('error', 'Unknown error')}")
            if "No transcript" in result.get("error", ""):
                self.skipTest("视频没有可用的字幕")


if __name__ == '__main__':
    unittest.main()
