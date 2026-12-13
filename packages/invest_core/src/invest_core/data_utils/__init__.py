"""
数据工具模块

提供股票代码格式化、K 线加载等公共工具。
"""

from invest_core.data_utils.symbol import format_symbol_for_tencent, format_symbol_for_sina, infer_market
from invest_core.data_utils.metrics import calc_today_pct, calc_total_pct
from invest_core.data_utils.kline_loader import load_kline_from_file, load_kline_from_stdin, load_kline_from_dict

__all__ = [
    "format_symbol_for_tencent",
    "format_symbol_for_sina",
    "infer_market",
    "calc_today_pct",
    "calc_total_pct",
    "load_kline_from_file",
    "load_kline_from_stdin",
    "load_kline_from_dict",
]
