#!/usr/bin/env python3
"""
列出所有可用的选股器类型和字段预设
"""

import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from utils import require_tvscreener

tvs = require_tvscreener()


def main():
    print("=" * 80)
    print("📊 tvscreener - 可用的选股器类型")
    print("=" * 80)
    print()

    screeners = [
        ("Stock", "股票 (A股、港股、美股等)"),
        ("Crypto", "加密货币"),
        ("Forex", "外汇货币对"),
        ("Bond", "政府和企业债券"),
        ("Futures", "期货合约"),
        ("Coin", "CEX 和 DEX 币种"),
    ]

    for name, desc in screeners:
        print(f"📌 {name} 选股器")
        print(f"   描述: {desc}")
        try:
            screener_class = getattr(tvs, f"{name}Screener")
            ss = screener_class()
            df = ss.get()
            print(f"   状态: ✅ 可用 (获取到 {len(df)} 条数据)")
        except Exception as e:
            print(f"   状态: ⚠️  错误: {str(e)[:50]}")
        print()

    print("=" * 80)
    print("📋 可用的字段预设")
    print("=" * 80)
    print()

    try:
        from tvscreener import list_presets
        presets = list_presets()
        if presets:
            for preset in sorted(presets):
                print(f"  • {preset}")
        else:
            print("  未找到预设")
    except Exception as e:
        print(f"  ⚠️  列出预设失败: {str(e)[:50]}")

    print()
    print("=" * 80)
    print("💡 快速使用示例")
    print("=" * 80)
    print("""
# 使用特定选股器
from tvscreener import StockScreener
ss = StockScreener()
df = ss.get()

# 使用字段预设
from tvscreener import StockScreener, STOCK_VALUATION_FIELDS
ss = StockScreener()
ss.specific_fields = STOCK_VALUATION_FIELDS
df = ss.get()

# 搜索字段
from tvscreener import StockField
rsi_fields = StockField.search("rsi")
print(f"找到 {len(rsi_fields)} 个 RSI 相关字段")
    """)
    print()


if __name__ == "__main__":
    main()
