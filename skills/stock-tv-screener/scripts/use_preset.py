#!/usr/bin/env python3
"""
Use a field preset for quick analysis.
"""

import argparse
import sys

try:
    import tvscreener as tvs
except ImportError:
    print("❌ tvscreener not installed. Run: uv add tvscreener")
    sys.exit(1)


def list_available_presets():
    """List all available presets."""
    try:
        from tvscreener import list_presets
        presets = list_presets()
        if presets:
            print("Available presets:")
            for preset in sorted(presets):
                print(f"  • {preset}")
        else:
            print("No presets available")
    except Exception as e:
        print(f"Error listing presets: {e}")


def main():
    parser = argparse.ArgumentParser(
        description="Use a field preset for quick market analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List all available presets
  python scripts/use_preset.py --list
  
  # Use stock valuation preset
  python scripts/use_preset.py --preset stock_valuation
  
  # Use stock performance preset with market filter
  python scripts/use_preset.py --preset stock_performance --market AMERICA
        """
    )

    parser.add_argument("--list", action="store_true", help="List all available presets")
    parser.add_argument("--preset", help="Preset name to use")
    parser.add_argument("--market", help="Market filter (AMERICA, CHINA, HONGKONG, etc.)")
    parser.add_argument("--limit", type=int, default=20, help="Number of rows to show (default: 20)")

    args = parser.parse_args()

    if args.list:
        list_available_presets()
        return

    if not args.preset:
        parser.print_help()
        print("\n❌ Please specify --preset or use --list to see available presets")
        return

    print("=" * 80)
    print(f"📊 Using preset: {args.preset}")
    print("=" * 80)
    print()

    try:
        # Determine which screener to use based on preset name
        preset_lower = args.preset.lower()
        if preset_lower.startswith("stock"):
            from tvscreener import StockScreener, get_preset
            screener = StockScreener()
            fields = get_preset(args.preset)
        elif preset_lower.startswith("crypto"):
            from tvscreener import CryptoScreener, get_preset
            screener = CryptoScreener()
            fields = get_preset(args.preset)
        elif preset_lower.startswith("forex"):
            from tvscreener import ForexScreener, get_preset
            screener = ForexScreener()
            fields = get_preset(args.preset)
        elif preset_lower.startswith("bond"):
            from tvscreener import BondScreener, get_preset
            screener = BondScreener()
            fields = get_preset(args.preset)
        elif preset_lower.startswith("futures"):
            from tvscreener import FuturesScreener, get_preset
            screener = FuturesScreener()
            fields = get_preset(args.preset)
        elif preset_lower.startswith("coin"):
            from tvscreener import CoinScreener, get_preset
            screener = CoinScreener()
            fields = get_preset(args.preset)
        else:
            print(f"❌ Unknown preset type: {args.preset}")
            print("   Preset should start with: stock, crypto, forex, bond, futures, coin")
            return

        if fields:
            print(f"✅ Loaded {len(fields)} fields from preset")
            print(f"   Fields: {', '.join(str(f) for f in fields[:5])}{'...' if len(fields) > 5 else ''}")
            screener.specific_fields = fields
        else:
            print(f"⚠️  No fields found for preset: {args.preset}")

        if args.market:
            try:
                from tvscreener import Market
                market_enum = getattr(Market, args.market.upper(), None)
                if market_enum:
                    screener.set_markets(market_enum)
                    print(f"✅ Filtered to market: {args.market}")
                else:
                    print(f"⚠️  Unknown market: {args.market}, using default")
            except Exception as e:
                print(f"⚠️  Could not set market: {e}")

        print()
        print("⏳ Fetching data...")
        df = screener.get()

        print(f"✅ Got {len(df)} rows")
        print()

        # Show data
        print("=" * 80)
        print("📋 Results (first {} rows):".format(min(args.limit, len(df))))
        print("=" * 80)
        print()

        # Try to beautify if available
        try:
            if preset_lower.startswith("stock"):
                from tvscreener import StockField, beautify
                df_display = beautify(df.head(args.limit), StockField)
                print(df_display.to_string(index=False))
            else:
                print(df.head(args.limit).to_string(index=False))
        except Exception:
            print(df.head(args.limit).to_string(index=False))

        print()
        print("=" * 80)
        print(f"💡 Total columns: {len(df.columns)}")
        print(f"💡 Total rows: {len(df)}")
        print("=" * 80)

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
