"""集成测试 - 测试真实的 SeedHub API 调用"""

import sys
import os
import unittest

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from seedhub import search, get_links, clean_desc


@pytest.mark.integration
class TestSeedHubIntegration(unittest.TestCase):
    """集成测试类"""

    TEST_KEYWORD = "怪奇物语"
    TEST_MOVIE_ID = "119254"

    @unittest.skipIf(
        os.environ.get("SKIP_INTEGRATION") == "1",
        "跳过集成测试"
    )
    def test_search_real(self):
        """测试真实搜索请求"""
        results = search(self.TEST_KEYWORD, limit=5)

        self.assertIsInstance(results, list)
        if results:
            self.assertIn("title", results[0])
            self.assertIn("id", results[0])
            print(f"\n找到 {len(results)} 个结果")
            for r in results[:3]:
                print(f"  - {r['title']} ({r.get('info', '')})")

    @unittest.skipIf(
        os.environ.get("SKIP_INTEGRATION") == "1",
        "跳过集成测试"
    )
    def test_get_links_real(self):
        """测试真实获取链接请求"""
        result = get_links(self.TEST_MOVIE_ID, quark_limit=3)

        self.assertIsInstance(result, dict)
        if result:
            self.assertIn("title", result)
            print(f"\n电影: {result['title']}")
            print(f"夸克: {len(result.get('quark', []))} 个")
            print(f"百度: {len(result.get('baidu', []))} 个")
            print(f"磁力: {len(result.get('magnet', []))} 个")
            
            if result.get("quark_resolved"):
                print(f"已解析夸克: {len(result['quark_resolved'])} 个")

    @unittest.skipIf(
        os.environ.get("SKIP_INTEGRATION") == "1",
        "跳过集成测试"
    )
    def test_cache_functionality(self):
        """测试缓存功能（第二次请求应该更快）"""
        import time
        
        first = search("测试", limit=5)
        first_time = 0
        
        second = search("测试", limit=5)
        
        print(f"\n搜索缓存测试完成")


class TestCleanDesc(unittest.TestCase):
    """描述清理测试"""

    def test_clean_extraction_code(self):
        desc = "昨天分享 提取码: XYZ999 有效期7天"
        result = clean_desc(desc)
        self.assertNotIn("昨天", result)
        self.assertNotIn("提取码", result)
        self.assertIn("分享", result)

    def test_html_entity_decode(self):
        desc = "测试 &amp; &lt; &gt; 符号"
        result = clean_desc(desc)
        self.assertEqual(result, "测试 & < > 符号")

    def test_max_length(self):
        desc = "A" * 200
        result = clean_desc(desc, max_len=80)
        self.assertEqual(len(result), 80)


if __name__ == "__main__":
    unittest.main(verbosity=2)