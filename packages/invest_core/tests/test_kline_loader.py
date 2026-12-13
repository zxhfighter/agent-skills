import pytest
import json
import sys
import os
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_utils.kline_loader import (
    validate_kline_data,
    normalize_kline_data,
    load_kline_from_file,
    load_kline_from_dict,
)

SAMPLE_KLINE = [
    {
        "Date": "2026-03-28",
        "Open": 17.5,
        "High": 18.0,
        "Low": 17.2,
        "Close": 17.8,
        "Volume": 500000,
    },
    {
        "Date": "2026-03-31",
        "Open": 17.8,
        "High": 18.5,
        "Low": 17.6,
        "Close": 18.3,
        "Volume": 600000,
    },
]


class TestValidateKlineData:

    def test_valid_list_with_required_columns(self):
        assert validate_kline_data(SAMPLE_KLINE) is True

    def test_missing_columns_returns_false(self):
        bad_data = [{"Date": "2026-03-28", "Open": 17.5}]
        assert validate_kline_data(bad_data) is False

    def test_empty_list_returns_false(self):
        assert validate_kline_data([]) is False

    def test_valid_dataframe(self):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame(SAMPLE_KLINE)
        assert validate_kline_data(df) is True

    def test_dataframe_missing_columns(self):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame([{"Date": "2026-03-28", "Open": 17.5}])
        assert validate_kline_data(df) is False


class TestNormalizeKlineData:

    def test_list_passthrough(self):
        result = normalize_kline_data(SAMPLE_KLINE)
        assert result is SAMPLE_KLINE

    def test_dataframe_conversion(self):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame(SAMPLE_KLINE)
        result = normalize_kline_data(df)
        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0]["Date"] == "2026-03-28"
        assert result[0]["Close"] == 17.8
        assert result[1]["Close"] == 18.3


class TestLoadKlineFromFile:

    def test_load_valid_json_file(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(SAMPLE_KLINE, f)
            tmp_path = f.name

        try:
            result = load_kline_from_file(tmp_path)
            assert result is not None
            assert len(result) == 2
            assert result[0]["Date"] == "2026-03-28"
            assert result[0]["Close"] == 17.8
            assert result[1]["Volume"] == 600000
        finally:
            os.unlink(tmp_path)

    def test_load_nonexistent_file(self):
        result = load_kline_from_file("/tmp/nonexistent_603727_kline.json")
        assert result is None

    def test_load_invalid_json(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            f.write("{invalid json}")
            tmp_path = f.name

        try:
            result = load_kline_from_file(tmp_path)
            assert result is None
        finally:
            os.unlink(tmp_path)

    def test_load_file_with_missing_columns(self):
        bad_data = [{"Date": "2026-03-28", "Open": 17.5}]
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(bad_data, f)
            tmp_path = f.name

        try:
            result = load_kline_from_file(tmp_path)
            assert result is None
        finally:
            os.unlink(tmp_path)


class TestLoadKlineFromDict:

    def test_valid_dict_list(self):
        result = load_kline_from_dict(SAMPLE_KLINE)
        assert result is not None
        assert len(result) == 2
        assert result[0]["Date"] == "2026-03-28"
        assert result[1]["Close"] == 18.3

    def test_invalid_dict(self):
        bad_data = [{"symbol": "603727", "price": 17.8}]
        result = load_kline_from_dict(bad_data)
        assert result is None
