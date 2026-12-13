"""SVG to Image 测试"""

import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from convert import (
    CJK_FONT_CANDIDATES,
    inject_cjk_font_fallbacks,
    merge_font_families,
    optimize_svg,
    resolve_output_path,
    reuse_cached_result,
    validate_conversion_args,
    get_best_cjk_font,
    _detect_available_cjk_fonts,
)
from batch_convert import batch_convert


class TestConvert(unittest.TestCase):
    """转换功能测试"""

    def test_optimize_svg(self):
        svg = '''<svg>
            <rect x="10" y="10"/>
            <circle cx="50" cy="50"/>
        </svg>'''
        
        result = optimize_svg(svg)
        self.assertNotIn('\n', result)
        self.assertNotIn('  ', result)
    
    def test_svg_file_exists(self):
        test_svg = Path(__file__).parent.parent / "test-svg.svg"
        self.assertTrue(test_svg.exists(), f"测试文件不存在: {test_svg}")

    def test_resolve_output_path_uses_input_stem(self):
        output_path = resolve_output_path("demo/input-file.svg", None, "png")
        self.assertEqual(output_path, "input-file.png")

    def test_validate_conversion_args_rejects_invalid_quality(self):
        test_svg = Path(__file__).parent.parent / "test-svg.svg"
        with self.assertRaises(ValueError):
            validate_conversion_args(str(test_svg), "png", 1.0, 96, 120)

    def test_merge_font_families_replaces_unavailable_cjk_with_system_font(self):
        """merge_font_families 应把不可用字体替换为系统实际可用的 CJK 字体，将通用字体放到最后。"""
        merged = merge_font_families("WenQuanYi Micro Hei, monospace")
        best = get_best_cjk_font()

        # 最优先的可用 CJK 字体应在列表中
        self.assertIn(best, merged)
        # 通用字体应展现
        self.assertIn("monospace", merged)
        # 不应带引号
        self.assertNotIn('"PingFang SC"', merged)
        # 可用字体应在列表开头（在通用字体前面）
        best_pos = merged.index(best)
        mono_pos = merged.index("monospace")
        self.assertLess(best_pos, mono_pos)

    def test_inject_cjk_font_fallbacks_updates_existing_text_font_family(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg">'
            '<text font-family="WenQuanYi Micro Hei, monospace">基金</text>'
            "</svg>"
        )

        result = inject_cjk_font_fallbacks(svg)
        text_element = ET.fromstring(result).find("{http://www.w3.org/2000/svg}text")
        font_family = text_element.get("font-family", "")

        best = get_best_cjk_font()
        # 系统最优先的 CJK 字体应出现在列表中
        self.assertIn(best, font_family)
        # 文本内容不变
        self.assertEqual(text_element.text, "基金")

    def test_inject_cjk_font_fallbacks_sets_font_family_for_cjk_text_without_font(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg">'
            '<text>股票价格波动</text>'
            "</svg>"
        )

        result = inject_cjk_font_fallbacks(svg)
        text_element = ET.fromstring(result).find("{http://www.w3.org/2000/svg}text")
        font_family = text_element.get("font-family", "")

        # 应至少包含系统最优先的 CJK 字体
        best = get_best_cjk_font()
        self.assertIn(best, font_family)
        # 应包含所有系统可用的 CJK 字体
        for font in _detect_available_cjk_fonts():
            self.assertIn(font, font_family)

    def test_inject_cjk_font_fallbacks_keeps_non_cjk_svg_unchanged(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg">'
            '<text font-family="sans-serif">Hello World</text>'
            "</svg>"
        )

        result = inject_cjk_font_fallbacks(svg)

        self.assertEqual(result, svg)

    def test_reuse_cached_result_copies_to_explicit_output(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            cache_file = Path(temp_dir) / "cached.png"
            output_file = Path(temp_dir) / "custom" / "target.png"
            cache_file.write_bytes(b"cached image bytes")

            reused = reuse_cached_result(str(cache_file), str(output_file))

            self.assertEqual(reused, str(output_file))
            self.assertTrue(output_file.exists())
            self.assertEqual(output_file.read_bytes(), b"cached image bytes")

    def test_batch_convert_non_recursive_uses_expected_output_paths(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            input_dir = temp_path / "input"
            output_dir = temp_path / "output"
            input_dir.mkdir()
            (input_dir / "a.svg").write_text("<svg/>", encoding="utf-8")
            (input_dir / "b.svg").write_text("<svg/>", encoding="utf-8")

            with patch("batch_convert.convert_svg") as mock_convert_svg:
                summary = batch_convert(str(input_dir), str(output_dir), output_format="png")

            called_outputs = [call.kwargs["output_path"] for call in mock_convert_svg.call_args_list]
            self.assertEqual(summary, {"success": 2, "failed": 0, "total": 2})
            self.assertEqual(
                called_outputs,
                [
                    str(output_dir / "a.png"),
                    str(output_dir / "b.png"),
                ],
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
