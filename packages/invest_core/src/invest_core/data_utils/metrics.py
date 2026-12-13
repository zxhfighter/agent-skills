"""
收益率与涨跌幅计算规则（共享）
"""

from __future__ import annotations


def calc_today_pct(curr: float, prev: float) -> float:
    """
    今日涨跌幅百分比
    - prev 为 0 时视为 0（避免除零）
    """
    if prev == 0:
        return 0.0
    return (curr / prev - 1.0) * 100.0


def calc_total_pct(curr: float, cost: float) -> float:
    """
    累计盈亏率（统一口径）：
    - 成本 < 0：((curr - cost) / abs(cost)) * 100
    - 成本 = 0：100.0
    - 成本 > 0：((curr - cost) / cost) * 100
    """
    if cost < 0:
        return (curr - cost) / abs(cost) * 100.0
    if cost == 0:
        return 100.0
    return (curr - cost) / cost * 100.0

