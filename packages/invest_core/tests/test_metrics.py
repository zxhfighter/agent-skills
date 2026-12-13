"""
core.data_utils.metrics 模块单元测试
"""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CORE_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
sys.path.insert(0, CORE_DIR)

from invest_core.data_utils.metrics import calc_today_pct, calc_total_pct


class TestCalcTodayPct:
    def test_regular_case(self):
        assert round(calc_today_pct(11, 10), 2) == 10.0

    def test_zero_prev_close(self):
        assert calc_today_pct(11, 0) == 0.0


class TestCalcTotalPct:
    def test_positive_cost(self):
        assert round(calc_total_pct(11, 8), 2) == 37.5

    def test_negative_cost(self):
        assert round(calc_total_pct(11, -5), 2) == 320.0

    def test_zero_cost(self):
        assert calc_total_pct(11, 0) == 100.0

