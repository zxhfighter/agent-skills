"""集成测试，测试真实的 PaddleOCR API 调用。"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
import pytest

# 添加 scripts 目录到 Python 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

from paddleocr_parse import main

class TestIntegration(unittest.TestCase):
    """集成测试类。"""
    
    def setUp(self):
        """设置测试环境。"""
        # 检查环境变量是否配置
        self.api_url = os.environ.get('PADDLEOCR_API_URL')
        self.access_token = os.environ.get('PADDLEOCR_ACCESS_TOKEN')
        
        if not self.api_url or not self.access_token:
            self.skipTest("PADDLEOCR_API_URL 或 PADDLEOCR_ACCESS_TOKEN 环境变量未配置")
        
        # 创建测试图片文件
        self.test_image_path = self._create_test_image()
    
    def _create_test_image(self):
        """创建测试图片文件。"""
        # 创建一个简单的测试图片（使用 Pillow 创建）
        from PIL import Image, ImageDraw, ImageFont
        
        # 创建一个 200x100 的图片
        image = Image.new('RGB', (200, 100), color='white')
        draw = ImageDraw.Draw(image)
        
        # 添加一些文本
        try:
            # 尝试使用系统字体
            font = ImageFont.truetype('Arial', 12)
        except:
            # 如果没有 Arial 字体，使用默认字体
            font = ImageFont.load_default()
        
        draw.text((10, 10), "Test document", fill='black', font=font)
        draw.text((10, 30), "This is a test", fill='black', font=font)
        
        # 保存为临时文件
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
            image_path = f.name
        
        image.save(image_path)
        return image_path
    
    def tearDown(self):
        """清理测试环境。"""
        # 删除测试文件
        if hasattr(self, 'test_image_path') and os.path.exists(self.test_image_path):
            os.unlink(self.test_image_path)
    
    @pytest.mark.integration
    def test_integration_with_image(self):
        """测试使用真实 API 解析图片。"""
        # 测试解析图片
        with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
            output_path = f.name
        
        try:
            # 调用 main 函数，使用真实 API
            sys.argv = ['paddleocr_parse.py', self.test_image_path, '-o', output_path]
            main()
            
            # 检查输出文件是否存在
            self.assertTrue(os.path.exists(output_path))
            
            # 检查输出文件内容
            with open(output_path, 'r', encoding='utf-8') as f:
                import json
                result = json.load(f)
                self.assertIn('result', result)
                self.assertIn('layoutParsingResults', result['result'])
        finally:
            # 清理输出文件
            if os.path.exists(output_path):
                os.unlink(output_path)

if __name__ == '__main__':
    unittest.main()
