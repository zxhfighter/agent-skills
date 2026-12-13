"""
统一数据结构契约

定义所有技能共用的数据类型，包括 K 线、行情、技能返回值等。
"""

from datetime import datetime
from typing import Optional, List, Any, Dict
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field


class Market(str, Enum):
    """市场类型"""
    CN = "CN"
    HK = "HK"
    US = "US"
    FUND = "FUND"
    AUTO = "AUTO"


class KlinePeriod(str, Enum):
    """K 线周期"""
    DAY = "day"
    WEEK = "week"
    MONTH = "month"


class KlineData(BaseModel):
    """标准 K 线数据"""
    Date: str = Field(..., description="日期 YYYY-MM-DD")
    Open: float
    High: float
    Low: float
    Close: float
    Volume: float = Field(default=0.0, description="成交量")

    model_config = ConfigDict(extra="allow")


class QuoteData(BaseModel):
    """标准行情数据"""
    symbol: str = Field(..., description="股票代码")
    name: str = Field(default="", description="股票名称")
    price: float = Field(default=0.0, description="当前价格")
    change_pct: float = Field(default=0.0, description="涨跌幅(%)")
    volume: float = Field(default=0.0, description="成交量")
    amount: float = Field(default=0.0, description="成交额")
    timestamp: Optional[datetime] = Field(default=None, description="时间戳")

    model_config = ConfigDict(extra="allow")


class SkillResult(BaseModel):
    """技能统一返回格式"""
    status: str = Field(..., description="success/error")
    data: Optional[Any] = Field(default=None, description="业务数据")
    data_ref: Optional[str] = Field(default=None, description="本地缓存 URI")
    message: Optional[str] = Field(default=None, description="提示信息")
    error: Optional[str] = Field(default=None, description="错误信息")


class KlineResult(SkillResult):
    """K线技能返回"""
    data: Optional[List[Dict[str, Any]]] = Field(default=None, description="K线数据列表")


class IndicatorResult(SkillResult):
    """指标技能返回"""
    data: Optional[List[Dict[str, Any]]] = Field(default=None, description="指标数据列表")
