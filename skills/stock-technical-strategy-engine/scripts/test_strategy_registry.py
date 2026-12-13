#!/usr/bin/env python3

from __future__ import annotations

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from templates.pattern_templates import detect_double_bottom  # type: ignore[import-not-found]
from templates.registry import STRATEGY_REGISTRY, TEMPLATE_ORDER, filter_strategies  # type: ignore[import-not-found]


def test_registry_exposes_template_order_and_categories():
    names = [item["name"] for item in STRATEGY_REGISTRY]
    categories = {item["category"] for item in STRATEGY_REGISTRY}

    assert TEMPLATE_ORDER == names
    assert {"trend", "pattern", "momentum", "volume-price"}.issubset(categories)


def test_registry_keeps_existing_detector_reference():
    double_bottom = next(item for item in STRATEGY_REGISTRY if item["name"] == "double-bottom-breakout")

    assert double_bottom["detector"] is detect_double_bottom
    assert double_bottom["bias"] == "buy"


def test_registry_items_expose_market_period_and_default_flag():
    for item in STRATEGY_REGISTRY:
        assert "market" in item
        assert "period" in item
        assert "enabled_by_default" in item
        assert isinstance(item["market"], tuple)
        assert isinstance(item["period"], tuple)
        assert isinstance(item["enabled_by_default"], bool)


def test_filter_strategies_supports_market_period_and_enabled_filter():
    sample_registry = [
        {
            "name": "cn-day-enabled",
            "category": "trend",
            "bias": "buy",
            "detector": lambda df: df,
            "market": ("CN",),
            "period": ("day",),
            "enabled_by_default": True,
        },
        {
            "name": "all-week-disabled",
            "category": "pattern",
            "bias": "sell",
            "detector": lambda df: df,
            "market": ("CN", "HK", "US"),
            "period": ("week",),
            "enabled_by_default": False,
        },
    ]

    cn_day = filter_strategies(market="CN", period="day", registry=sample_registry)
    week_all = filter_strategies(period="week", enabled_only=False, registry=sample_registry)

    assert [item["name"] for item in cn_day] == ["cn-day-enabled"]
    assert [item["name"] for item in week_all] == ["all-week-disabled"]
