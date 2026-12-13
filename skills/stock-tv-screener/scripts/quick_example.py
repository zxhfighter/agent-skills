#!/usr/bin/env python3
"""
Quick examples demonstrating the new tvscreener features.
"""

import sys

try:
    import tvscreener as tvs
except ImportError:
    print("❌ tvscreener not installed. Run: uv add tvscreener")
    sys.exit(1)


def example_1_basic_screeners():
    """Example 1: Use all 6 screener types"""
    print("=" * 80)
    print("📊 Example 1: All 6 Screener Types")
    print("=" * 80)
    print()

    screeners = [
        ("Stock", tvs.StockScreener),
        ("Crypto", tvs.CryptoScreener),
        ("Forex", tvs.ForexScreener),
        ("Bond", tvs.BondScreener),
        ("Futures", tvs.FuturesScreener),
        ("Coin", tvs.CoinScreener),
    ]

    for name, screener_class in screeners:
        try:
            ss = screener_class()
            df = ss.get()
            print(f"✅ {name}: {len(df)} rows")
        except Exception as e:
            print(f"❌ {name}: Error - {e}")

    print()


def example_2_fluent_api():
    """Example 2: Fluent API with select() and where()"""
    print("=" * 80)
    print("🔗 Example 2: Fluent API (select() + where())")
    print("=" * 80)
    print()

    try:
        from tvscreener import StockScreener, StockField

        ss = StockScreener()
        ss.select(
            StockField.NAME,
            StockField.PRICE,
            StockField.CHANGE_PERCENT,
            StockField.VOLUME
        )
        ss.where(StockField.PRICE > 50)
        ss.where(StockField.CHANGE_PERCENT > 0)

        df = ss.get()
        print(f"✅ Query returned {len(df)} rows")
        print()
        print(df.head(10).to_string(index=False))

    except Exception as e:
        print(f"❌ Error: {e}")

    print()


def example_3_field_discovery():
    """Example 3: Field discovery and search"""
    print("=" * 80)
    print("🔍 Example 3: Field Discovery & Search")
    print("=" * 80)
    print()

    try:
        from tvscreener import StockField

        # Search for RSI fields
        rsi_fields = StockField.search("rsi")
        print(f"🔍 Found {len(rsi_fields)} RSI-related fields:")
        for field in rsi_fields[:5]:
            print(f"   • {field}")
        if len(rsi_fields) > 5:
            print(f"   ... and {len(rsi_fields) - 5} more")

        print()

        # Get technical indicators
        technicals = StockField.technicals()
        print(f"📊 Found {len(technicals)} technical indicator fields")

    except Exception as e:
        print(f"❌ Error: {e}")

    print()


def example_4_field_presets():
    """Example 4: Using field presets"""
    print("=" * 80)
    print("📦 Example 4: Field Presets")
    print("=" * 80)
    print()

    try:
        from tvscreener import StockScreener, list_presets, get_preset

        # List all presets
        presets = list_presets()
        print(f"📋 Available presets ({len(presets)}):")
        for preset in sorted(presets):
            print(f"   • {preset}")

        print()

        # Use a preset
        if "stock_valuation" in presets:
            ss = StockScreener()
            fields = get_preset("stock_valuation")
            ss.specific_fields = fields
            df = ss.get()
            print(f"✅ Using 'stock_valuation' preset: {len(fields)} fields, {len(df)} rows")
            print(f"   Fields: {', '.join(str(f) for f in fields[:5])}...")

    except Exception as e:
        print(f"❌ Error: {e}")

    print()


def example_5_time_intervals():
    """Example 5: Time intervals for technical indicators"""
    print("=" * 80)
    print("⏱️ Example 5: Time Intervals")
    print("=" * 80)
    print()

    try:
        from tvscreener import StockScreener, StockField

        ss = StockScreener()

        # Get RSI with different intervals
        rsi_1h = StockField.RELATIVE_STRENGTH_INDEX_14.with_interval("60")
        rsi_4h = StockField.RELATIVE_STRENGTH_INDEX_14.with_interval("240")

        ss.specific_fields = [
            StockField.NAME,
            StockField.PRICE,
            rsi_1h,
            rsi_4h,
        ]

        df = ss.get()
        print(f"✅ Got data with multiple time intervals: {len(df)} rows")
        print(f"   Columns: {list(df.columns)}")

    except Exception as e:
        print(f"⚠️  Note: Time intervals may not be supported in all versions")
        print(f"    Error: {e}")

    print()


def main():
    print("🚀 tvscreener - Quick Feature Examples")
    print("=" * 80)
    print()

    try:
        example_1_basic_screeners()
        example_2_fluent_api()
        example_3_field_discovery()
        example_4_field_presets()
        example_5_time_intervals()

        print("=" * 80)
        print("🎉 All examples completed!")
        print("=" * 80)
        print()
        print("📚 More resources:")
        print("   • Visual Code Generator: https://deepentropy.github.io/tvscreener/")
        print("   • Full Documentation: https://deepentropy.github.io/tvscreener/docs/")

    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
