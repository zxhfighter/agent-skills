# README_USAGE

Practical usage guide for this skill + mapping to API references.

Environment requirement: use `python3` with version `>=3.10` (recommended: conda `workshop` env).

## What's New (Major Update!)

This library has been significantly enhanced with:

- **6 screener types**: Stock, Crypto, Forex, Bond, Futures, Coin
- **13,000+ fields** across all screener types (up from ~300)
- **MCP Server Integration** - Model Context Protocol support
- **Fluent API** - `select()` and `where()` methods
- **Field presets** - curated field groups
- **Type-safe validation** - catches mismatches early
- **Time intervals** - Any interval (1m, 5m, 1h, 1D, 1W, 1M)
- **TradingView-style formatting** - colored output with `beautify()`
- **Streaming/Auto-update** - continuous data fetching

## 1) Preferred execution order

1. Use `scripts/query_symbol.py` for a fast single-symbol snapshot.
2. Use `scripts/use_preset.py` for quick analysis with field presets.
3. Use `scripts/list_screeners.py` to discover all available screener types.
4. Use `scripts/quick_example.py` to see all new features in action.
5. Use `scripts/custom_query.py` for custom fields and filters.
6. Use `scripts/discover_fields.py` when field names are unknown.
7. If still insufficient, write direct Python using the native tvscreener API.

## 2) Script examples (NEW!)

```bash
# List all available screener types and presets
python3 scripts/list_screeners.py

# Use a field preset (stock_valuation, stock_performance, etc.)
python3 scripts/use_preset.py --preset stock_valuation
python3 scripts/use_preset.py --preset stock_performance --market AMERICA --limit 30

# See all new features in action
python3 scripts/quick_example.py

# List all available presets
python3 scripts/use_preset.py --list
```

## 3) Script examples (legacy, still works)

```bash
# Tencent (HK)
python3 scripts/query_symbol.py --symbol HKEX:700 --market HONGKONG

# Moutai (A-share)
python3 scripts/custom_query.py --market CHINA --symbol SHSE:600519 --fields NAME,PRICE,CHANGE_PERCENT,VOLUME,RELATIVE_STRENGTH_INDEX_14,MACD_LEVEL_12_26,MACD_SIGNAL_12_26,MACD_HIST,SIMPLE_MOVING_AVERAGE_20,SIMPLE_MOVING_AVERAGE_50,SIMPLE_MOVING_AVERAGE_200,EXPONENTIAL_MOVING_AVERAGE_20,EXPONENTIAL_MOVING_AVERAGE_50,EXPONENTIAL_MOVING_AVERAGE_200,BOLLINGER_UPPER_BAND_20,BOLLINGER_LOWER_BAND_20,STOCHASTIC_PERCENTK_14_3_3,STOCHASTIC_PERCENTD_14_3_3,AVERAGE_TRUE_RANGE_14,MOVING_AVERAGES_RATING --filter "NAME=600519"

# CSI300 ETF (A-share ETF)
python3 scripts/custom_query.py --market CHINA --symbol SHSE:510300 --filter "NAME=510300"

# BIDU (US)
python3 scripts/custom_query.py --market AMERICA --symbol NASDAQ:BIDU --filter "NAME=BIDU"
```

## 4) New: Native Python examples (6 screener types)

```python
from tvscreener import (
    StockScreener, CryptoScreener, ForexScreener,
    BondScreener, FuturesScreener, CoinScreener
)

# Stock Screener (original)
ss = StockScreener()
df = ss.get()

# Crypto Screener
cs = CryptoScreener()
df = cs.get()

# Forex Screener
fs = ForexScreener()
df = fs.get()

# Bond Screener (NEW)
bs = BondScreener()
df = bs.get()

# Futures Screener (NEW)
futs = FuturesScreener()
df = futs.get()

# Coin Screener (NEW)
coins = CoinScreener()
df = coins.get()
```

## 5) New: Fluent API with select() and where()

```python
from tvscreener import StockScreener, StockField

ss = StockScreener()
ss.select(
    StockField.NAME,
    StockField.PRICE,
    StockField.CHANGE_PERCENT,
    StockField.VOLUME,
    StockField.MARKET_CAPITALIZATION
)
ss.where(StockField.MARKET_CAPITALIZATION > 1e9)
ss.where(StockField.CHANGE_PERCENT > 5)
ss.where(StockField.SECTOR.isin(['Technology', 'Healthcare']))
df = ss.get()
```

## 6) New: Field Discovery & Search

```python
from tvscreener import StockField

# Search fields by name or label
rsi_fields = StockField.search("rsi")
print(f"Found {len(rsi_fields)} RSI-related fields")

# Get all technical indicator fields
technicals = StockField.technicals()
print(f"Found {len(technicals)} technical fields")

# Get recommendation fields
recommendations = StockField.recommendations()
```

## 7) New: Field Presets

```python
from tvscreener import (
    StockScreener, get_preset, list_presets,
    STOCK_VALUATION_FIELDS, STOCK_DIVIDEND_FIELDS
)

# See all available presets
print(list_presets())

# Use presets directly
ss = StockScreener()
ss.specific_fields = STOCK_VALUATION_FIELDS + STOCK_DIVIDEND_FIELDS
df = ss.get()

# Or get preset by name
fields = get_preset('stock_performance')
```

## 8) New: Time Intervals

```python
from tvscreener import StockScreener, StockField

ss = StockScreener()

# Get RSI with 1-hour interval
rsi_1h = StockField.RELATIVE_STRENGTH_INDEX_14.with_interval("60")

# Available intervals: 1, 5, 15, 30, 60, 120, 240, 1D, 1W, 1M
ss.specific_fields = [
    StockField.NAME,
    StockField.PRICE,
    rsi_1h,
    StockField.MACD_LEVEL_12_26.with_interval("240"),  # 4-hour MACD
]
df = ss.get()
```

## 9) New: TradingView-style Formatting

```python
import tvscreener as tvs

# Get raw data
ss = tvs.StockScreener()
df = ss.get()

# Apply TradingView styling
styled = tvs.beautify(df, tvs.StockField)

# Display in Jupyter/IPython (shows colored output)
styled
```

## 10) New: Streaming / Auto-update

```python
import tvscreener as tvs

# Basic streaming with iteration limit
ss = tvs.StockScreener()
for df in ss.stream(interval=10, max_iterations=5):
    print(f"Got {len(df)} rows")

# Streaming with callback
from datetime import datetime

def on_update(df):
    print(f"Updated at {datetime.now()}: {len(df)} rows")

ss = tvs.StockScreener()
try:
    for df in ss.stream(interval=5, on_update=on_update):
        # Process data
        pass
except KeyboardInterrupt:
    print("Stopped streaming")
```

## 11) New: MCP Server (Model Context Protocol)

```bash
# Run MCP server
tvscreener-mcp

# Register with Claude Code
claude mcp add tvscreener -- tvscreener-mcp
```

**MCP Tools available:**
- `discover_fields` - Search 3500+ available fields by keyword
- `custom_query` - Flexible queries with any fields and filters
- `search_stocks` / `search_crypto` / `search_forex` - Simplified screeners
- `get_top_movers` - Get top gainers/losers

## 12) Field/filter conventions (legacy)

- Field example (full technical template): `PRICE`, `CHANGE_PERCENT`, `VOLUME`, `RELATIVE_STRENGTH_INDEX_14`, `MACD_LEVEL_12_26`, `MACD_SIGNAL_12_26`, `MACD_HIST`, `SIMPLE_MOVING_AVERAGE_20/50/200`, `EXPONENTIAL_MOVING_AVERAGE_20/50/200`, `BOLLINGER_UPPER_BAND_20`, `BOLLINGER_LOWER_BAND_20`, `STOCHASTIC_PERCENTK_14_3_3`, `STOCHASTIC_PERCENTD_14_3_3`, `AVERAGE_TRUE_RANGE_14`, `MOVING_AVERAGES_RATING`
- Interval field: `RELATIVE_STRENGTH_INDEX_14|60`
- Filter ops: `=`, `!=`, `>`, `<`, `>=`, `<=`
- String-like fields (`NAME`, `ACTIVE_SYMBOL`, `EXCHANGE`) are treated as strings.

## 13) Native Python fallback (legacy)

Use this when scripts cannot express the requested logic.

```python
from tvscreener import StockScreener, StockField, Market

ss = StockScreener()
ss.set_markets(Market.HONGKONG)
ss.set_range(0, 200)

ss.select(
    StockField.NAME,
    StockField.PRICE,
    StockField.CHANGE_PERCENT,
    StockField.RELATIVE_STRENGTH_INDEX_14,
    StockField.MACD_LEVEL_12_26,
)
ss.where(StockField.NAME == "700")

print(ss.get().to_json(orient="records", force_ascii=False, indent=2))
```

## 14) API reference map

- Screeners: `references/api/screeners.md`
- Fields: `references/api/fields.md`
- Filters: `references/api/filters.md`
- Enums/Markets: `references/api/enums.md`

## 15) Known caveats

- Exchange prefix may differ in returned symbol (`SHSE:600519` vs `SSE:600519`).
- If `with_interval()` combinations fail, fallback to base daily fields first.

## 16) Code Generator & Documentation

- **Visual Code Generator**: https://deepentropy.github.io/tvscreener/
  - Select from 6 screener types
  - Build filters visually with 13,000+ fields
  - Generate ready-to-use Python code

- **Full Documentation**: https://deepentropy.github.io/tvscreener/docs/
  - Quick Start: Get up and running in 5 minutes
  - Filtering: Complete filtering reference
  - Stock Screening: Value, momentum, dividend strategies
  - Technical Analysis: RSI, MACD, multi-timeframe
  - API Reference: Screeners, Fields, Enums
  - Interactive Jupyter notebooks
