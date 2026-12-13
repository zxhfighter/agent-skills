"""
股票代码格式化工具

提供股票代码格式化、市场推断等公共函数。
"""

import re
from typing import Optional


def format_symbol_for_tencent(symbol: str, market: str = "CN") -> str:
    """
    将股票代码转换为腾讯财经格式

    Args:
        symbol: 股票代码 (如 600519, AAPL, 00700)
        market: 市场类型 (CN/HK/US)

    Returns:
        腾讯格式的股票代码 (如 sh600519, usAAPL, hk00700)
    """
    prefix, code = parse_symbol_prefix(symbol)
    if prefix:
        return f"{prefix}{code}"

    symbol = str(symbol).strip()

    if market.upper() == "CN":
        symbol = symbol.zfill(6)
        if symbol.startswith("6") or symbol.startswith("9") or symbol.startswith("11"):
            return f"sh{symbol}"
        else:
            return f"sz{symbol}"
    elif market.upper() == "HK":
        return f"hk{symbol.zfill(5)}"
    elif market.upper() == "US":
        return f"us{symbol.upper()}"

    return symbol


def format_symbol_for_sina(symbol: str, market: str = "CN") -> str:
    """
    将股票代码转换为新浪财经格式

    Args:
        symbol: 股票代码
        market: 市场类型

    Returns:
        新浪格式的股票代码
    """
    symbol = str(symbol).strip()

    if market.upper() == "CN":
        symbol = symbol.zfill(6)
        if symbol.startswith("6") or symbol.startswith("9"):
            return f"sh{symbol}"
        else:
            return f"sz{symbol}"
    elif market.upper() == "HK":
        return f"hk{symbol.zfill(5)}"
    elif market.upper() == "US":
        return f"us{symbol.upper()}"

    return symbol


def format_symbol_for_eastmoney(symbol: str, market: str = "CN") -> str:
    """
    将股票代码转换为东方财富格式

    Args:
        symbol: 股票代码
        market: 市场类型

    Returns:
        东方财富格式的股票代码
    """
    symbol = str(symbol).strip()

    if market.upper() == "CN":
        symbol = symbol.zfill(6)
        if symbol.startswith("6") or symbol.startswith("9"):
            return f"1.{symbol}"
        else:
            return f"0.{symbol}"
    elif market.upper() == "HK":
        return f"116.{symbol.zfill(5)}"
    elif market.upper() == "US":
        return f"105.{symbol.upper()}"

    return symbol


def symbol_upper(symbol: str) -> str:
    """处理美股代码，转换为大写"""
    symbol = str(symbol).strip()
    if re.match(r"^[a-zA-Z]+$", symbol):
        return symbol.upper()
    return symbol


def infer_market(symbol: str) -> str:
    """
    根据股票代码推断市场类型

    Args:
        symbol: 股票代码

    Returns:
        市场类型 (CN/HK/US)
    """
    symbol = str(symbol).strip()

    if re.match(r"^[a-zA-Z]+$", symbol):
        return "US"
    elif len(symbol) == 5 and symbol.isdigit():
        return "HK"
    elif len(symbol) == 6 and symbol.isdigit():
        return "CN"

    return "CN"


def parse_symbol_prefix(symbol: str) -> tuple[Optional[str], str]:
    """
    解析股票代码的前缀

    Args:
        symbol: 带前缀的股票代码 (如 sh600519, sz000001)

    Returns:
        (前缀, 纯代码), 如 ("sh", "600519")
    """
    symbol = str(symbol).strip()

    prefixes = ["sh", "sz", "hk", "us"]
    for prefix in prefixes:
        if symbol.lower().startswith(prefix):
            code = symbol[len(prefix):]
            return prefix, code

    return None, symbol


def normalize_symbol(symbol: str, market: Optional[str] = None) -> tuple[str, str]:
    """
    标准化股票代码

    Args:
        symbol: 股票代码
        market: 可选的市场类型

    Returns:
        (标准化代码, 市场类型)
    """
    prefix, code = parse_symbol_prefix(symbol)

    if prefix:
        prefix_map = {"sh": "CN", "sz": "CN", "hk": "HK", "us": "US"}
        inferred_market = prefix_map.get(prefix, "CN")
    elif market:
        inferred_market = market.upper()
    else:
        inferred_market = infer_market(code)

    return code, inferred_market
