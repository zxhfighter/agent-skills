"""单元测试 - 测试各个函数的功能"""

import os
import sys
import unittest
from unittest.mock import patch, MagicMock

# 添加 scripts 目录到 Python 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

from fetch_transcript import (
    normalize_video_id,
    fetch_transcript_with_api,
    fetch_transcript_with_rapidapi,
    fetch_transcript,
    list_available_transcripts
)


class TestNormalizeVideoID(unittest.TestCase):
    """测试视频 URL/ID 归一化"""

    def test_keeps_plain_video_id(self):
        self.assertEqual(normalize_video_id("ZacjOVVgoLY"), "ZacjOVVgoLY")

    def test_extracts_video_id_from_watch_url(self):
        self.assertEqual(
            normalize_video_id("https://www.youtube.com/watch?v=ZacjOVVgoLY"),
            "ZacjOVVgoLY",
        )

    def test_extracts_video_id_from_short_url(self):
        self.assertEqual(
            normalize_video_id("https://youtu.be/ZacjOVVgoLY"),
            "ZacjOVVgoLY",
        )

    def test_extracts_video_id_from_shorts_url(self):
        self.assertEqual(
            normalize_video_id("https://www.youtube.com/shorts/ZacjOVVgoLY"),
            "ZacjOVVgoLY",
        )

    def test_rejects_invalid_url(self):
        with self.assertRaises(ValueError):
            normalize_video_id("https://example.com/video")


class TestFetchTranscriptWithAPI(unittest.TestCase):
    """测试 youtube-transcript-api 数据源"""

    @patch('youtube_transcript_api.YouTubeTranscriptApi')
    def test_successful_fetch(self, mock_api_class):
        """测试成功获取字幕"""
        # 模拟 API 响应
        mock_api = MagicMock()
        mock_api_class.return_value = mock_api
        
        mock_transcript = MagicMock()
        mock_transcript.text = "Hello world"
        mock_transcript.start = 0.0
        mock_transcript.duration = 5.0
        
        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter([mock_transcript]))
        mock_result.language = "English"
        mock_result.language_code = "en"
        mock_result.is_generated = False
        
        mock_api.fetch.return_value = mock_result
        
        result = fetch_transcript_with_api("test_video_id", languages=["en"])
        
        self.assertTrue(result["success"])
        self.assertEqual(result["video_id"], "test_video_id")
        self.assertEqual(result["text"], "Hello world")
        self.assertEqual(result["source"], "youtube-transcript-api")
        self.assertEqual(len(result["transcript"]), 1)
        self.assertEqual(result["language"], "English")
        
    @patch('youtube_transcript_api.YouTubeTranscriptApi')
    def test_api_error(self, mock_api_class):
        """测试 API 错误"""
        mock_api = MagicMock()
        mock_api_class.return_value = mock_api
        mock_api.fetch.side_effect = Exception("Video unavailable")
        
        result = fetch_transcript_with_api("invalid_video_id", languages=["en"])
        
        self.assertFalse(result["success"])
        self.assertIn("youtube-transcript-api failed", result["error"])

    @patch('youtube_transcript_api.YouTubeTranscriptApi')
    def test_no_transcript_available(self, mock_api_class):
        """测试视频没有字幕"""
        mock_api = MagicMock()
        mock_api_class.return_value = mock_api
        mock_api.fetch.side_effect = Exception("No transcript available")
        
        result = fetch_transcript_with_api("video_without_transcript", languages=["en"])
        
        self.assertFalse(result["success"])
        self.assertIn("youtube-transcript-api failed", result["error"])


class TestFetchTranscriptWithRapidAPI(unittest.TestCase):
    """测试 RapidAPI 数据源"""

    @patch('fetch_transcript.requests.get')
    @patch('fetch_transcript.RAPIDAPI_KEY', 'test_key')
    def test_successful_fetch(self, mock_get):
        """测试成功获取字幕"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {"text": "Hello", "start": 0.0, "duration": 2.0},
                {"text": "World", "start": 2.0, "duration": 2.0}
            ]
        }
        mock_get.return_value = mock_response
        
        result = fetch_transcript_with_rapidapi("test_video_id")
        
        self.assertTrue(result["success"])
        self.assertEqual(result["video_id"], "test_video_id")
        self.assertEqual(result["text"], "Hello World")
        self.assertEqual(result["source"], "rapidapi")
        self.assertEqual(len(result["transcript"]), 2)

    @patch('fetch_transcript.requests.get')
    @patch('fetch_transcript.RAPIDAPI_KEY', 'test_key')
    def test_api_error(self, mock_get):
        """测试 API 返回错误状态码"""
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.text = "Not found"
        mock_response.raise_for_status.side_effect = Exception("404 Client Error")
        mock_get.return_value = mock_response
        
        result = fetch_transcript_with_rapidapi("invalid_video_id")
        
        self.assertFalse(result["success"])
        # 错误信息可能是 "RapidAPI request failed" 或 "RapidAPI processing failed"
        self.assertIn("RapidAPI", result["error"])

    @patch('fetch_transcript.requests.get')
    @patch('fetch_transcript.RAPIDAPI_KEY', 'test_key')
    def test_no_results(self, mock_get):
        """测试 API 返回空结果"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"other_data": "value"}
        mock_get.return_value = mock_response
        
        result = fetch_transcript_with_rapidapi("video_without_transcript")
        
        self.assertFalse(result["success"])
        self.assertIn("No transcript available", result["error"])

    @patch('fetch_transcript.RAPIDAPI_KEY', None)
    def test_missing_api_key(self):
        """测试缺少 API Key"""
        result = fetch_transcript_with_rapidapi("test_video_id")
        
        self.assertFalse(result["success"])
        self.assertIn("RAPIDAPI_KEY not configured", result["error"])


class TestFetchTranscript(unittest.TestCase):
    """测试主函数"""

    @patch('fetch_transcript.fetch_transcript_with_api')
    def test_primary_source_success(self, mock_api):
        """测试主要数据源成功"""
        mock_api.return_value = {
            "video_id": "test_id",
            "success": True,
            "text": "Test text",
            "source": "youtube-transcript-api"
        }
        
        result = fetch_transcript("test_id", languages=["en"])
        
        self.assertTrue(result["success"])
        self.assertEqual(result["source"], "youtube-transcript-api")
        mock_api.assert_called_once_with("test_id", ["en"])

    @patch('fetch_transcript.fetch_transcript_with_rapidapi')
    @patch('fetch_transcript.fetch_transcript_with_api')
    def test_fallback_to_rapidapi(self, mock_api, mock_rapidapi):
        """测试回退到 RapidAPI"""
        mock_api.return_value = {
            "video_id": "test_id",
            "success": False,
            "error": "API failed"
        }
        mock_rapidapi.return_value = {
            "video_id": "test_id",
            "success": True,
            "text": "Test text",
            "source": "rapidapi"
        }
        
        result = fetch_transcript("test_id", languages=["en"])
        
        self.assertTrue(result["success"])
        self.assertEqual(result["source"], "rapidapi")
        mock_api.assert_called_once()
        mock_rapidapi.assert_called_once_with("test_id")

    @patch('fetch_transcript.fetch_transcript_with_rapidapi')
    def test_force_rapidapi(self, mock_rapidapi):
        """测试强制使用 RapidAPI"""
        mock_rapidapi.return_value = {
            "video_id": "test_id",
            "success": True,
            "text": "Test text",
            "source": "rapidapi"
        }
        
        result = fetch_transcript("test_id", use_rapidapi=True)
        
        self.assertTrue(result["success"])
        mock_rapidapi.assert_called_once_with("test_id")

    def test_invalid_video_id(self):
        """测试无效的视频 ID"""
        result = fetch_transcript("")
        
        self.assertFalse(result["success"])
        self.assertIn("Invalid video ID", result["error"])

    @patch('fetch_transcript.fetch_transcript_with_api')
    def test_accepts_watch_url_input(self, mock_api):
        """测试主函数接受 YouTube watch URL"""
        mock_api.return_value = {
            "video_id": "ZacjOVVgoLY",
            "success": True,
            "text": "Test text",
            "source": "youtube-transcript-api"
        }

        result = fetch_transcript("https://www.youtube.com/watch?v=ZacjOVVgoLY")

        self.assertTrue(result["success"])
        mock_api.assert_called_once_with("ZacjOVVgoLY", None)

    def test_rejects_invalid_video_url(self):
        """测试主函数拒绝无效 URL"""
        result = fetch_transcript("https://example.com/video")

        self.assertFalse(result["success"])
        self.assertIn("Invalid YouTube URL or video ID", result["error"])


class TestListAvailableTranscripts(unittest.TestCase):
    """测试列出可用字幕功能"""

    @patch('youtube_transcript_api.YouTubeTranscriptApi')
    def test_successful_list(self, mock_api_class):
        """测试成功列出字幕"""
        mock_api = MagicMock()
        mock_api_class.return_value = mock_api
        
        # 模拟字幕列表
        mock_transcript1 = MagicMock()
        mock_transcript1.language = "English"
        mock_transcript1.language_code = "en"
        mock_transcript1.is_generated = False
        mock_transcript1.is_translatable = True
        
        mock_transcript2 = MagicMock()
        mock_transcript2.language = "Chinese"
        mock_transcript2.language_code = "zh"
        mock_transcript2.is_generated = True
        mock_transcript2.is_translatable = True
        
        mock_result = [mock_transcript1, mock_transcript2]
        mock_api.list.return_value = mock_result
        
        result = list_available_transcripts("test_video_id")
        
        self.assertTrue(result["success"])
        self.assertEqual(result["video_id"], "test_video_id")
        self.assertEqual(len(result["transcripts"]), 2)
        self.assertEqual(result["transcripts"][0]["language"], "English")
        self.assertEqual(result["transcripts"][0]["language_code"], "en")
        self.assertEqual(result["transcripts"][1]["language"], "Chinese")
        self.assertEqual(result["transcripts"][1]["language_code"], "zh")

    @patch('youtube_transcript_api.YouTubeTranscriptApi')
    def test_list_error(self, mock_api_class):
        """测试列出字幕时出错"""
        mock_api = MagicMock()
        mock_api_class.return_value = mock_api
        mock_api.list.side_effect = Exception("Video not found")
        
        result = list_available_transcripts("invalid_video_id")
        
        self.assertFalse(result["success"])
        self.assertIn("Failed to list transcripts", result["error"])

    @patch('youtube_transcript_api.YouTubeTranscriptApi')
    def test_list_accepts_youtube_url(self, mock_api_class):
        """测试列出字幕接口接受 YouTube URL"""
        mock_api = MagicMock()
        mock_api_class.return_value = mock_api
        mock_api.list.return_value = []

        result = list_available_transcripts("https://youtu.be/ZacjOVVgoLY")

        self.assertTrue(result["success"])
        self.assertEqual(result["video_id"], "ZacjOVVgoLY")
        mock_api.list.assert_called_once_with("ZacjOVVgoLY")


if __name__ == '__main__':
    unittest.main()
