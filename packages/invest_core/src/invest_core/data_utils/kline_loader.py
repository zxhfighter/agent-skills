"""
K 线数据加载工具

提供从文件、stdin、dict 加载 K 线数据的功能。
"""

from __future__ import annotations

import json
import sys
from typing import Optional, List, Dict, Any, Union, TYPE_CHECKING
from pathlib import Path

if TYPE_CHECKING:
    import pandas as pd

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False


REQUIRED_COLUMNS = ["Date", "Open", "High", "Low", "Close"]


def validate_kline_data(data: Union[List[Dict], pd.DataFrame]) -> bool:
    """
    验证 K 线数据的有效性

    Args:
        data: K 线数据

    Returns:
        是否有效
    """
    if not HAS_PANDAS:
        if isinstance(data, list) and len(data) > 0:
            first_item = data[0]
            return all(col in first_item for col in REQUIRED_COLUMNS)
        return False

    if isinstance(data, pd.DataFrame):
        return all(col in data.columns for col in REQUIRED_COLUMNS)

    if isinstance(data, list) and len(data) > 0:
        first_item = data[0]
        return all(col in first_item for col in REQUIRED_COLUMNS)

    return False


def normalize_kline_data(data: Union[List[Dict], pd.DataFrame]) -> List[Dict[str, Any]]:
    """
    规范化 K 线数据为统一格式

    Args:
        data: K 线数据

    Returns:
        标准化的 K 线数据列表
    """
    if not HAS_PANDAS:
        return data if isinstance(data, list) else []

    if isinstance(data, pd.DataFrame):
        return data.to_dict(orient="records")

    return data if isinstance(data, list) else []


def load_kline_from_file(filepath: str) -> Optional[List[Dict[str, Any]]]:
    """
    从本地 JSON 文件加载 K 线数据

    Args:
        filepath: 文件路径

    Returns:
        K 线数据列表，失败返回 None
    """
    try:
        path = Path(filepath)
        if not path.exists():
            print(f"文件不存在: {filepath}")
            return None

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if not validate_kline_data(data):
            print(f"文件数据格式不正确，缺少必要字段: {REQUIRED_COLUMNS}")
            return None

        return normalize_kline_data(data)

    except json.JSONDecodeError as e:
        print(f"JSON 解析失败: {e}")
        return None
    except Exception as e:
        print(f"加载文件失败: {e}")
        return None


def load_kline_from_stdin() -> Optional[List[Dict[str, Any]]]:
    """
    从标准输入读取 K 线数据

    Returns:
        K 线数据列表，失败返回 None
    """
    try:
        stdin_data = sys.stdin.read()
        if not stdin_data.strip():
            print("标准输入为空")
            return None

        data = json.loads(stdin_data)

        if not validate_kline_data(data):
            print(f"输入数据格式不正确，缺少必要字段: {REQUIRED_COLUMNS}")
            return None

        return normalize_kline_data(data)

    except json.JSONDecodeError as e:
        print(f"JSON 解析失败: {e}")
        return None
    except Exception as e:
        print(f"读取标准输入失败: {e}")
        return None


def load_kline_from_dict(data: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    """
    从字典数据加载 K 线数据

    Args:
        data: K 线数据字典

    Returns:
        K 线数据列表，失败返回 None
    """
    if not validate_kline_data(data):
        print(f"数据格式不正确，缺少必要字段: {REQUIRED_COLUMNS}")
        return None

    return normalize_kline_data(data)


def load_kline(
    source: str = "api",
    symbol: Optional[str] = None,
    market: str = "CN",
    period: str = "day",
    limit: int = 30,
    data_file: Optional[str] = None,
) -> Optional[List[Dict[str, Any]]]:
    """
    统一的 K 线数据加载入口

    Args:
        source: 数据来源 (api/file/stdin)
        symbol: 股票代码
        market: 市场类型
        period: K 线周期
        limit: 数据条数
        data_file: 数据文件路径

    Returns:
        K 线数据列表
    """
    if source == "file":
        if not data_file:
            print("使用 --source file 时必须指定 --data-file")
            return None
        return load_kline_from_file(data_file)

    if source == "stdin":
        return load_kline_from_stdin()

    if source == "api":
        if not symbol:
            print("使用 --source api 时必须指定股票代码")
            return None

        from invest_core.data_fetcher import TencentClient

        client = TencentClient()
        result = client.get_kline(symbol, market, period, limit)

        if result.status == "success" and result.data:
            return result.data

        print(f"获取数据失败: {result.error}")
        return None

    print(f"未知的数据来源: {source}")
    return None
