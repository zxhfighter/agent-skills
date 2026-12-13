#!/usr/bin/env python3

import json
import os
import sys
import unittest
from io import StringIO
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import get_sector_data


class TestGetSectorData(unittest.TestCase):
    def test_format_sector_result(self):
        result = get_sector_data.format_sector_result(
            [{"name": "金融信息服务", "change": 4.9}],
            [{"name": "燃料电池", "change": -6.62}],
            source="eastmoney",
        )

        self.assertEqual(
            result,
            {
                "top": [{"name": "金融信息服务", "change": 4.9}],
                "bottom": [{"name": "燃料电池", "change": -6.62}],
                "degraded": False,
                "source": "eastmoney",
            },
        )

    @patch("get_sector_data.fetch_top_bottom_sectors", return_value={"top": [{"name": "金融信息服务", "change": 4.9}], "bottom": [{"name": "燃料电池", "change": -6.62}], "source": "eastmoney"})
    def test_main_prints_json(self, mock_fetch_top_bottom_sectors):
        buffer = StringIO()
        with patch("sys.stdout", buffer):
            exit_code = get_sector_data.main()

        self.assertEqual(exit_code, 0)
        output = json.loads(buffer.getvalue())
        self.assertEqual(output["top"][0]["name"], "金融信息服务")
        self.assertEqual(output["bottom"][0]["change"], -6.62)
        self.assertFalse(output["degraded"])
        self.assertEqual(output["source"], "eastmoney")

    @patch("get_sector_data.fetch_top_bottom_sectors", side_effect=RuntimeError("network error"))
    def test_main_degrades_to_structured_json_on_failure(self, mock_fetch_top_bottom_sectors):
        buffer = StringIO()
        with patch("sys.stdout", buffer):
            exit_code = get_sector_data.main()

        self.assertEqual(exit_code, 0)
        output = json.loads(buffer.getvalue())
        self.assertEqual(output["top"], [])
        self.assertEqual(output["bottom"], [])
        self.assertTrue(output["degraded"])
        self.assertEqual(output["source"], "unavailable")
        self.assertIn("network error", output["message"])

    @patch("get_sector_data.fetch_top_bottom_sectors", side_effect=RuntimeError("network error"))
    def test_main_returns_non_zero_on_failure_in_strict_mode(self, mock_fetch_top_bottom_sectors):
        buffer = StringIO()
        with patch("sys.stderr", buffer):
            exit_code = get_sector_data.main(["--strict"])

        self.assertEqual(exit_code, 1)
        self.assertIn("network error", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
