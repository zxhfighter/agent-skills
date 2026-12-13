import unittest
import os
import sys
from unittest.mock import patch, MagicMock

# 添加 scripts 目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from paddleocr_parse import (
    parse_args,
    is_url,
    load_input_bytes,
    extract_markdown_text,
    main,
)


class TestPaddleOCRParse(unittest.TestCase):
    def test_is_url(self):
        self.assertTrue(is_url('https://example.com/document.pdf'))
        self.assertTrue(is_url('http://example.com/image.jpg'))
        self.assertFalse(is_url('local-file.pdf'))
        self.assertFalse(is_url('/tmp/test.png'))

    def test_parse_args(self):
        """测试命令行参数解析"""
        with patch('sys.argv', ['paddleocr_parse.py', 'test.jpg']):
            args = parse_args()
            self.assertEqual(args.input, 'test.jpg')
            self.assertEqual(args.type, 'image')
            self.assertIsNone(args.output)
            self.assertFalse(args.use_doc_orientation_classify)
            self.assertFalse(args.use_doc_unwarping)
            self.assertFalse(args.use_chart_recognition)

        with patch('sys.argv', ['paddleocr_parse.py', 'test.pdf', '-t', 'pdf', '-o', 'output.json', '--use-doc-orientation-classify', '--use-doc-unwarping']):
            args = parse_args()
            self.assertEqual(args.input, 'test.pdf')
            self.assertEqual(args.type, 'pdf')
            self.assertEqual(args.output, 'output.json')
            self.assertTrue(args.use_doc_orientation_classify)
            self.assertTrue(args.use_doc_unwarping)
            self.assertFalse(args.use_chart_recognition)

    def test_extract_markdown_text(self):
        result = {
            'result': {
                'layoutParsingResults': [
                    {'markdown': {'text': '# Page 1'}},
                    {'markdown': {'text': 'Page 2 content'}},
                ]
            }
        }
        self.assertEqual(extract_markdown_text(result), '# Page 1\n\nPage 2 content')

    @patch('paddleocr_parse.requests.get')
    def test_load_input_bytes_from_url(self, mock_get):
        mock_response = MagicMock()
        mock_response.content = b'remote bytes'
        mock_get.return_value = mock_response

        content = load_input_bytes('https://example.com/document.pdf')

        self.assertEqual(content, b'remote bytes')
        mock_get.assert_called_once_with('https://example.com/document.pdf', timeout=30)

    @patch('os.environ.get')
    @patch('os.path.exists')
    @patch('builtins.open', new_callable=MagicMock)
    @patch('paddleocr_parse.requests.Session.post')
    def test_main_success(self, mock_post, mock_open, mock_exists, mock_getenv):
        """测试主函数成功情况"""
        # 模拟环境变量
        mock_getenv.side_effect = lambda key, default=None: {
            'PADDLEOCR_API_URL': 'https://example.com/api',
            'PADDLEOCR_ACCESS_TOKEN': 'test_token'
        }.get(key, default)

        # 模拟文件存在
        mock_exists.return_value = True

        # 模拟文件读取
        mock_file = MagicMock()
        mock_file.read.return_value = b'test file content'
        mock_open.return_value.__enter__.return_value = mock_file

        # 模拟 API 响应
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'result': {
                'layoutParsingResults': [
                    {
                        'markdown': {
                            'text': 'Test markdown text'
                        }
                    }
                ]
            }
        }
        mock_post.return_value = mock_response

        # 测试无输出文件的情况
        with patch('sys.argv', ['paddleocr_parse.py', 'test.jpg']):
            with patch('builtins.print') as mock_print:
                main()
                mock_print.assert_called_with('Test markdown text')

    @patch('os.environ.get')
    def test_missing_env_vars(self, mock_getenv):
        """测试缺少环境变量的情况"""
        # 模拟缺少环境变量
        mock_getenv.side_effect = lambda key, default=None: {
            'PADDLEOCR_API_URL': None,
            'PADDLEOCR_ACCESS_TOKEN': 'test_token'
        }.get(key, default)

        with patch('sys.argv', ['paddleocr_parse.py', 'test.jpg']):
            with self.assertRaises(SystemExit):
                main()

    @patch('os.environ.get')
    @patch('os.path.exists')
    def test_file_not_found(self, mock_exists, mock_getenv):
        """测试文件不存在的情况"""
        # 模拟环境变量
        mock_getenv.side_effect = lambda key, default=None: {
            'PADDLEOCR_API_URL': 'https://example.com/api',
            'PADDLEOCR_ACCESS_TOKEN': 'test_token'
        }.get(key, default)

        # 模拟文件不存在
        mock_exists.return_value = False

        with patch('sys.argv', ['paddleocr_parse.py', 'nonexistent.jpg']):
            with self.assertRaises(SystemExit):
                main()

    @patch('os.environ.get')
    @patch('paddleocr_parse.requests.get')
    @patch('paddleocr_parse.requests.Session.post')
    def test_main_supports_remote_url_input(self, mock_post, mock_get, mock_getenv):
        """测试主函数支持远程 URL 输入"""
        mock_getenv.side_effect = lambda key, default=None: {
            'PADDLEOCR_API_URL': 'https://example.com/api',
            'PADDLEOCR_ACCESS_TOKEN': 'test_token'
        }.get(key, default)

        mock_download_response = MagicMock()
        mock_download_response.content = b'remote file content'
        mock_get.return_value = mock_download_response

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'result': {
                'layoutParsingResults': [
                    {'markdown': {'text': 'Remote markdown text'}}
                ]
            }
        }
        mock_post.return_value = mock_response

        with patch('sys.argv', ['paddleocr_parse.py', 'https://example.com/test.jpg']):
            with patch('builtins.print') as mock_print:
                main()
                mock_print.assert_called_with('Remote markdown text')


if __name__ == '__main__':
    unittest.main()
