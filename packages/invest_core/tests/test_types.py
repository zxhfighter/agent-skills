"""
core.types 模块单元测试
"""

import pytest
import sys
import os
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.types import (
    Market,
    KlinePeriod,
    KlineData,
    QuoteData,
    SkillResult,
    KlineResult,
    IndicatorResult
)


class TestMarket:
    """测试市场枚举"""

    def test_market_values(self):
        assert Market.CN.value == "CN"
        assert Market.HK.value == "HK"
        assert Market.US.value == "US"
        assert Market.AUTO.value == "AUTO"


class TestKlinePeriod:
    """测试K线周期枚举"""

    def test_period_values(self):
        assert KlinePeriod.DAY.value == "day"
        assert KlinePeriod.WEEK.value == "week"
        assert KlinePeriod.MONTH.value == "month"


class TestKlineData:
    """测试K线数据模型"""

    def test_valid_data(self):
        data = KlineData(
            Date="2024-01-01",
            Open=100.0,
            High=105.0,
            Low=99.0,
            Close=103.0,
            Volume=1000000.0
        )
        assert data.Date == "2024-01-01"
        assert data.Close == 103.0

    def test_default_volume(self):
        data = KlineData(
            Date="2024-01-01",
            Open=100.0,
            High=105.0,
            Low=99.0,
            Close=103.0
        )
        assert data.Volume == 0.0

    def test_extra_fields(self):
        data = KlineData(
            Date="2024-01-01",
            Open=100.0,
            High=105.0,
            Low=99.0,
            Close=103.0,
            Amount=100000.0
        )
        assert data.Amount == 100000.0


class TestQuoteData:
    """测试行情数据模型"""

    def test_valid_data(self):
        data = QuoteData(
            symbol="600519",
            name="贵州茅台",
            price=1500.0,
            change_pct=2.5,
            volume=1000000.0,
            amount=1500000000.0
        )
        assert data.symbol == "600519"
        assert data.price == 1500.0

    def test_default_timestamp(self):
        data = QuoteData(
            symbol="600519",
            price=1500.0,
            change_pct=2.5,
            volume=1000000.0,
            amount=1500000000.0
        )
        assert data.timestamp is None


class TestSkillResult:
    """测试技能返回结果模型"""

    def test_success_result(self):
        result = SkillResult(
            status="success",
            data={"key": "value"},
            message="操作成功"
        )
        assert result.status == "success"
        assert result.data == {"key": "value"}

    def test_error_result(self):
        result = SkillResult(
            status="error",
            error="请求失败"
        )
        assert result.status == "error"
        assert result.error == "请求失败"

    def test_data_ref(self):
        result = SkillResult(
            status="success",
            data_ref="sqlite:///cache/data.db"
        )
        assert result.data_ref == "sqlite:///cache/data.db"


class TestKlineResult:
    """测试K线返回结果模型"""

    def test_with_data(self):
        result = KlineResult(
            status="success",
            data=[{"Date": "2024-01-01", "Close": 100.0}]
        )
        assert result.status == "success"
        assert len(result.data) == 1


class TestIndicatorResult:
    """测试指标返回结果模型"""

    def test_with_indicator_data(self):
        result = IndicatorResult(
            status="success",
            data=[{"Date": "2024-01-01", "MA5": 100.0}]
        )
        assert result.status == "success"
        assert result.data[0]["MA5"] == 100.0
