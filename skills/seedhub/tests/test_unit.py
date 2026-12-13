"""单元测试 - 使用 mock 避免网络请求"""

import sys
import os
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import seedhub
from seedhub import (
    search,
    get_links,
    clean_desc,
    get_cache,
    set_cache,
)


class TestSearch(unittest.TestCase):
    """搜索功能测试"""

    @patch("seedhub.request_with_retry")
    def test_search_success(self, mock_request):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '''
            <a title="测试电影" class="image" href="/movies/123/"></a>
            <li>2024 / 电影</li>
            豆瓣评分: <a>8.5</a>
        '''
        mock_request.return_value = mock_response

        results = search("测试", limit=10)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "测试电影")
        self.assertEqual(results[0]["id"], "123")

    @patch("seedhub.request_with_retry")
    def test_search_no_results(self, mock_request):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '<html><body>无结果</body></html>'
        mock_request.return_value = mock_response

        results = search("不存在的电影", limit=10)

        self.assertEqual(len(results), 0)


class TestGetLinks(unittest.TestCase):
    """获取链接功能测试"""

    @patch("seedhub.request_with_retry")
    def test_get_links_success(self, mock_request):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '''
            <h1><a href="#">#</a> 测试电影</h1>
            <a href="/link_start/?redirect_to=pan_id_123&movie_title=test" data-link="quark"></a>
            <a href="/link_start/?redirect_to=pan_id_456&movie_title=test" data-link="baidu"></a>
            magnet:?xt=urn:btih:abc123
        '''
        mock_request.return_value = mock_response

        result = get_links("123", quark_limit=5)

        self.assertEqual(result["title"], "测试电影")
        self.assertEqual(len(result["quark"]), 1)
        self.assertEqual(len(result["baidu"]), 1)

    @patch("seedhub.request_with_retry")
    def test_get_links_http_error(self, mock_request):
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_request.return_value = mock_response

        result = get_links("999")

        self.assertEqual(result, {})


class TestCleanDesc(unittest.TestCase):
    """清理描述测试"""

    def test_remove_extraction_code(self):
        desc = "今天下载 提取码: ABC123 测试"
        result = clean_desc(desc)
        self.assertNotIn("今天", result)
        self.assertNotIn("提取码", result)

    def test_truncate_long_desc(self):
        desc = "A" * 100
        result = clean_desc(desc, max_len=50)
        self.assertEqual(len(result), 50)


class TestCache(unittest.TestCase):
    """缓存功能测试"""

    def setUp(self):
        import tempfile
        self.cache_dir = tempfile.mkdtemp()
        self.original_cache_dir = seedhub.CACHE_DIR
        seedhub.CACHE_DIR = self.cache_dir

    def tearDown(self):
        seedhub.CACHE_DIR = self.original_cache_dir

    def test_cache_roundtrip(self):
        test_data = {"key": "value", "list": [1, 2, 3]}
        set_cache("test_key", test_data)
        
        result = get_cache("test_key")
        self.assertEqual(result, test_data)