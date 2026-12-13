from unittest.mock import Mock, patch

import pytest

from invest_core.sector_service import fetch_top_bottom_sectors, fetch_top_sectors


class TestSectorService:
    @patch("invest_core.sector_service.request_json")
    def test_fetch_top_bottom_sectors_prefers_eastmoney(self, mock_request_json):
        mock_request_json.side_effect = [
            {"data": {"diff": [{"f14": "金融信息服务", "f3": 4.9}, {"f14": "激光设备", "f3": 3.52}]}},
            {"data": {"diff": [{"f14": "燃料电池", "f3": -6.62}, {"f14": "体育Ⅱ", "f3": -5.53}]}}
        ]

        result = fetch_top_bottom_sectors(limit=2)

        assert result["source"] == "eastmoney"
        assert result["top"][0] == {"name": "金融信息服务", "change": 4.9}
        assert result["bottom"][0] == {"name": "燃料电池", "change": -6.62}

    @patch("invest_core.sector_service.request_json")
    def test_fetch_top_bottom_sectors_falls_back_to_sina(self, mock_request_json):
        mock_request_json.side_effect = [
            RuntimeError("eastmoney top failed"),
            [{"name": "金融信息服务", "chg": "4.9"}, {"name": "激光设备", "chg": "3.52"}],
            [{"name": "燃料电池", "chg": "-6.62"}, {"name": "体育Ⅱ", "chg": "-5.53"}],
        ]

        result = fetch_top_bottom_sectors(limit=2)

        assert result["source"] == "sina"
        assert result["top"][0] == {"name": "金融信息服务", "change": 4.9}
        assert result["bottom"][0] == {"name": "燃料电池", "change": -6.62}

    @patch("invest_core.sector_service.request_json")
    def test_fetch_top_bottom_sectors_rejects_empty_data(self, mock_request_json):
        mock_request_json.side_effect = [
            {"data": {"diff": []}},
            {"data": {"diff": []}},
            [],
            [],
        ]

        with pytest.raises(RuntimeError, match="板块热力数据获取失败"):
            fetch_top_bottom_sectors(limit=2)

    @patch("invest_core.sector_service.request_json", side_effect=[RuntimeError("eastmoney failed"), RuntimeError("sina failed")])
    def test_fetch_top_bottom_sectors_raises_when_all_sources_fail(self, mock_request_json):
        with pytest.raises(RuntimeError, match="板块热力数据获取失败"):
            fetch_top_bottom_sectors(limit=2)

    @patch("invest_core.sector_service.fetch_top_bottom_sectors")
    def test_fetch_top_sectors_maps_to_pct(self, mock_fetch_top_bottom_sectors):
        mock_fetch_top_bottom_sectors.return_value = {
            "top": [{"name": "金融信息服务", "change": 4.9}],
            "bottom": [{"name": "燃料电池", "change": -6.62}],
            "source": "eastmoney",
        }

        result = fetch_top_sectors(limit=1)

        assert result == [{"name": "金融信息服务", "pct": 4.9}]
