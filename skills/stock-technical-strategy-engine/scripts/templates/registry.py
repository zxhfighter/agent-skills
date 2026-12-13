from __future__ import annotations

from templates.momentum_templates import (
    detect_macd_bearish_divergence,
    detect_macd_bullish_divergence,
    detect_oversold_rebound,
)
from templates.pattern_templates import (
    detect_bullish_engulfing_reversal,
    detect_double_bottom,
    detect_double_top,
    detect_hammer_reversal,
    detect_platform_breakout,
)
from templates.trend_templates import (
    detect_520_strategy,
    detect_low_volume_new_high,
    detect_low_volume_pullback,
    detect_ma20_below_reversal,
)
from templates.volume_price_templates import (
    detect_bottom_rebound_with_volume,
    detect_low_volume_behavior,
    detect_secondary_volume_breakout,
    detect_support_breakdown,
    detect_unusual_turnover,
    detect_volume_breakout,
    detect_volume_price_divergence,
    detect_volume_stagnation,
)

ALL_MARKETS = ("CN", "HK", "US")
ALL_PERIODS = ("day", "week", "month")


STRATEGY_REGISTRY = [
    {
        "name": "strategy-520-pullback",
        "category": "trend",
        "bias": "buy",
        "detector": detect_520_strategy,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 6,
    },
    {
        "name": "double-bottom-breakout",
        "category": "pattern",
        "bias": "buy",
        "detector": detect_double_bottom,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 9,
    },
    {
        "name": "double-top-breakdown",
        "category": "pattern",
        "bias": "sell",
        "detector": detect_double_top,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 9,
    },
    {
        "name": "macd-bullish-divergence",
        "category": "momentum",
        "bias": "buy",
        "detector": detect_macd_bullish_divergence,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 8,
    },
    {
        "name": "macd-bearish-divergence",
        "category": "momentum",
        "bias": "sell",
        "detector": detect_macd_bearish_divergence,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 8,
    },
    {
        "name": "volume-breakout",
        "category": "volume-price",
        "bias": "buy",
        "detector": detect_volume_breakout,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 5,
    },
    {
        "name": "volume-stagnation",
        "category": "volume-price",
        "bias": "sell",
        "detector": detect_volume_stagnation,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 5,
    },
    {
        "name": "low-volume-pullback",
        "category": "trend",
        "bias": "buy",
        "detector": detect_low_volume_pullback,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 5,
    },
    {
        "name": "platform-breakout",
        "category": "pattern",
        "bias": "buy",
        "detector": detect_platform_breakout,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 7,
    },
    {
        "name": "low-volume-new-high",
        "category": "trend",
        "bias": "buy",
        "detector": detect_low_volume_new_high,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 4,
    },
    {
        "name": "hammer-reversal",
        "category": "pattern",
        "bias": "buy",
        "detector": detect_hammer_reversal,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 3,
    },
    {
        "name": "support-breakdown",
        "category": "volume-price",
        "bias": "sell",
        "detector": detect_support_breakdown,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 6,
    },
    {
        "name": "bullish-engulfing-reversal",
        "category": "pattern",
        "bias": "buy",
        "detector": detect_bullish_engulfing_reversal,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 4,
    },
    {
        "name": "oversold-rebound",
        "category": "momentum",
        "bias": "buy",
        "detector": detect_oversold_rebound,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 4,
    },
    {
        "name": "bottom-rebound-with-volume",
        "category": "volume-price",
        "bias": "buy",
        "detector": detect_bottom_rebound_with_volume,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 6,
    },
    {
        "name": "ma20-below-reversal",
        "category": "trend",
        "bias": "buy",
        "detector": detect_ma20_below_reversal,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 5,
    },
    {
        "name": "unusual-turnover",
        "category": "volume-price",
        "bias": "buy",
        "detector": detect_unusual_turnover,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 6,
    },
    {
        "name": "volume-price-divergence",
        "category": "volume-price",
        "bias": "sell",
        "detector": detect_volume_price_divergence,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 7,
    },
    {
        "name": "low-volume-behavior",
        "category": "volume-price",
        "bias": "buy",
        "detector": detect_low_volume_behavior,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 5,
    },
    {
        "name": "secondary-volume-breakout",
        "category": "volume-price",
        "bias": "buy",
        "detector": detect_secondary_volume_breakout,
        "market": ALL_MARKETS,
        "period": ALL_PERIODS,
        "enabled_by_default": True,
        "weight": 8,
    },
]


def filter_strategies(
    market: str | None = None,
    period: str | None = None,
    enabled_only: bool = True,
    registry: list[dict] | None = None,
) -> list[dict]:
    source = registry or STRATEGY_REGISTRY
    results: list[dict] = []
    for item in source:
        if enabled_only and not item.get("enabled_by_default", True):
            continue
        if market and market not in item.get("market", ()):
            continue
        if period and period not in item.get("period", ()):
            continue
        results.append(item)
    return results


TEMPLATE_ORDER = [item["name"] for item in STRATEGY_REGISTRY]
DETECTORS = [item["detector"] for item in STRATEGY_REGISTRY]
