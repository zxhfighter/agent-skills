"""SVG 语法验证测试"""

from pathlib import Path
import sys
import unittest
from lxml import etree


SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))


class TestSVGValidation(unittest.TestCase):
    """SVG 语法验证测试"""

    def test_valid_svg_structure(self):
        from svg_painter import create_systemic_template
        svg = create_systemic_template("Test")
        
        try:
            etree.fromstring(svg.encode())
        except Exception as e:
            self.fail(f"无效的 SVG: {e}")

    def test_viewbox_attributes(self):
        from svg_painter import create_systemic_template
        svg = create_systemic_template("Test")
        
        tree = etree.fromstring(svg.encode())
        self.assertIsNotNone(tree.get("viewBox"))

    def test_required_namespaces(self):
        from svg_painter import create_systemic_template
        svg = create_systemic_template("Test")
        
        tree = etree.fromstring(svg.encode())
        ns = tree.nsmap
        self.assertIn("http://www.w3.org/2000/svg", ns.values())

    def test_warm_template_valid(self):
        from svg_painter import create_warm_template
        svg = create_warm_template("Test")
        
        tree = etree.fromstring(svg.encode())
        self.assertIn("svg", tree.tag)

    def test_geometric_template_valid(self):
        from svg_painter import create_geometric_template
        svg = create_geometric_template("Test")
        
        tree = etree.fromstring(svg.encode())
        self.assertIn("svg", tree.tag)

    def test_custom_viewbox_size_is_applied(self):
        from svg_painter import create_systemic_template

        svg = create_systemic_template("Scaled", width=640, height=240)

        tree = etree.fromstring(svg.encode())
        self.assertEqual(tree.get("viewBox"), "0 0 640 240")

    def test_title_is_xml_escaped(self):
        from svg_painter import create_warm_template

        svg = create_warm_template("A&B < Test")

        tree = etree.fromstring(svg.encode())
        text_nodes = tree.findall(".//{http://www.w3.org/2000/svg}text")
        self.assertTrue(any(node.text == "A&B < Test" for node in text_nodes))

    def test_snippet_valid(self):
        from snippets import EXAMPLES
        for name, svg in EXAMPLES.items():
            try:
                etree.fromstring(svg.encode())
            except Exception as e:
                self.fail(f"示例 {name} 无效: {e}")

    def test_snippet_label_is_xml_escaped(self):
        from snippets import SVGSnippet

        snippet = SVGSnippet.node(10, 20, "A&B <Node>")
        tree = etree.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{snippet}</svg>'.encode())
        text_nodes = tree.findall(".//{http://www.w3.org/2000/svg}text")
        self.assertEqual(text_nodes[0].text, "A&B <Node>")


if __name__ == "__main__":
    unittest.main()
