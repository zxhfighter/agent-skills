#!/usr/bin/env python3
"""
单元测试文件 - test_diagnose.py
用于覆盖基本面判定打分规则与合规排雷机制。
"""

import sys
import os
import pytest

# 引入核心诊断引擎
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from scripts.diagnose_engine import FundamentalDiagnoseEngine

def test_excellent_fundamental_score():
    """测试基本面极其优秀的个股打分表现"""
    data = {
        "symbol": "600519",
        "name": "贵州茅台",
        "market": "CN",
        "roe": 32.5,
        "debt_ratio": 12.8,
        "gross_margin": 91.5,
        "net_margin": 52.0,
        "revenue_growth": 18.2,
        "earnings_growth": 22.0,
        "pe_ttm": 25.5,
        "pb_ratio": 2.0,
        "warnings": [],
        "bulletins": []
    }
    
    rep = FundamentalDiagnoseEngine.diagnose(data)
    assert rep["score"] >= 2.0
    assert "🏆 卓越" in rep["rating"]
    assert rep["is_exploded"] is False
    assert any("盈利极佳" in r for r in rep["reasons"])
    assert any("财务极其稳健" in r for r in rep["reasons"])

def test_poor_fundamental_score():
    """测试基本面非常差、财务滑坡高负债的个股打分表现"""
    data = {
        "symbol": "000002",
        "name": "滑坡衰退股",
        "market": "CN",
        "roe": 3.2,
        "debt_ratio": 82.5,
        "gross_margin": 8.5,
        "net_margin": 1.2,
        "revenue_growth": -22.5,
        "earnings_growth": -65.0,
        "pe_ttm": 88.0,
        "pb_ratio": 0.8,
        "warnings": [],
        "bulletins": []
    }
    
    rep = FundamentalDiagnoseEngine.diagnose(data)
    assert rep["score"] <= -2.0
    assert "💀 极差" in rep["rating"] or "👎 恶化" in rep["rating"]
    assert rep["is_exploded"] is False
    assert any("高负债" in r or "负债深重" in r for r in rep["reasons"])
    assert any("营收萎缩" in r for r in rep["reasons"])

def test_exploded_one_strike_out():
    """测试巨潮合规信披立案警告一票否决防线"""
    data = {
        "symbol": "000003",
        "name": "欺诈造假股",
        "market": "CN",
        "roe": 18.5,
        "debt_ratio": 32.5,
        "bulletins": [
            {
                "title": "某股份有限公司关于收到中国证监会立案告知书的公告",
                "pub_date": "2026-05-20",
                "pdf_url": "http://static.cninfo.com.cn/test.pdf"
            }
        ]
    }
    
    rep = FundamentalDiagnoseEngine.diagnose(data)
    # 触发一票否决
    assert rep["score"] == -5.0
    assert rep["is_exploded"] is True
    assert "高危暴雷" in rep["rating"]
    assert any("立案告知书" in w for w in rep["warnings"])
    assert any("证监会立案" in r for r in rep["reasons"])

if __name__ == "__main__":
    pytest.main([__file__])
