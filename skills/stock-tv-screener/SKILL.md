---
name: stock-tv-screener
description: >
  Use when user asks about TradingView screening data, stock filtering, market queries
  with technical indicators, symbol search across 6 markets, or needs quantitative
  screening with 13,000+ fields. Fetches TradingView screener data for stocks, crypto,
  forex, bonds, futures and coins.
version: 1.2.0
author: 猎风者
dependency:
  python:
    - tvscreener>=1.0.0
  system: []
  env_vars: []
  internal: []
metadata:
  hermes:
    tags: [stock, screener, tradingview, screening, technical-analysis, market-query]
    related_skills: [stock-realtime-quote, stock-indicators-lake]
  last_updated: 2026-05-26
disable-model-invocation: true
---

# stock-tv-screener TradingView 选股数据技能

获取 TradingView 选股数据，支持 6 大市场类型和 13000+ 字段。是量化筛选和技术面选股的强大工具。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证 tvscreener 是否已安装
python3 -c "import tvscreener; print('✅ tvscreener 已安装:', tvscreener.__version__)"

# 2. 安装 tvscreener（如未安装）
uv add tvscreener

# 3. 如需 MCP 支持
uv add "tvscreener[mcp]"
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **数据完整性** | 必须返回筛选结果的股票代码、名称、价格、涨跌幅等基本信息 |
| **字段正确性** | 指定字段必须存在于对应市场中 |
| **格式兼容** | JSON 输出时格式正确，便于程序处理 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| `ImportError: cannot import name 'Market'` | 检查 Python 环境是否一致 | 确保 `uv add tvscreener` 和运行使用同一 Python 环境 |
| `zsh: command not found: 60,...` | 检查字段语法 | 使用单引号包裹 `--fields` 参数，避免 `FIELD\|60` 被 shell 解析 |
| 字段不存在错误 | 检查字段名是否正确 | 使用 `discover_fields.py` 搜索可用字段 |
| API 请求失败 | 检查网络连接 | 等待后重试，TradingView 可能存在限流 |

---

## 核心功能

- **6 大市场类型**：Stock、Crypto、Forex、Bond、Futures、Coin
- **13000+ 筛选字段**：价格、成交量、技术指标、财务数据等
- **技术指标筛选**：RSI、MACD、MA、布林带、KDJ 等
- **预设字段组**：stock_price、stock_valuation、stock_technical 等
- **流式更新**：支持定时刷新获取最新数据

---

## 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `--market` | string | 是 | - | 市场类型 (CHINA, HONGKONG, AMERICA 等) |
| `--symbol` | string | 否 | - | 股票代码筛选条件 |
| `--fields` | string | 否 | - | 返回字段列表（逗号分隔） |
| `--filter` | string | 否 | - | 筛选条件 |
| `--json` | flag | 否 | false | JSON 格式输出 |
| `--preset` | string | 否 | - | 使用预设字段组 |

---

## 调用示例

### 快速开始

```bash
# 预设单股查询
uv run python skills/stock-tv-screener/scripts/query_symbol.py --symbol HKEX:700 --market HONGKONG

# 自定义查询
uv run python skills/stock-tv-screener/scripts/custom_query.py --market CHINA --fields 'NAME,PRICE,CHANGE_PERCENT,VOLUME'

# 字段发现
uv run python skills/stock-tv-screener/scripts/discover_fields.py --keyword macd --limit 20

# 列出所有市场
uv run python skills/stock-tv-screener/scripts/list_screeners.py

# 使用预设
uv run python skills/stock-tv-screener/scripts/use_preset.py --preset stock_valuation
```

### 回归测试

```bash
bash skills/stock-tv-screener/scripts/test_markets.sh
```

---

## 数据说明

- **数据来源**：TradingView 官方 API
- **Python 版本**：需要 Python 3.10+
- **输出格式**：支持表格和 JSON
- **限流说明**：避免高频请求，建议间隔 1 秒以上

---

## 详细文档

详细 API 使用说明、字段参考、过滤规则请参阅：

- [使用指南](references/README_USAGE.md)
- [API 参考 - Screeners](references/api/screeners.md)
- [API 参考 - Fields](references/api/fields.md)
- [API 参考 - Filters](references/api/filters.md)
- [API 参考 - Enums](references/api/enums.md)

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. Python 环境不一致
> - **坑位表现**：`ImportError: cannot import name 'Market'` 通常由多个 Python 环境导致。
> - **防范对策**：确保 `uv add tvscreener` 和脚本运行使用同一个 Python 环境。
>
> ### 2. Shell 管道解析错误
> - **坑位表现**：`zsh: command not found: 60,...` 因为 `FIELD|60` 被 shell 当作管道解析。
> - **防范对策**：使用单引号包裹完整的 `--fields` 参数。
>
> ### 3. interval 字段兼容性问题
> - **坑位表现**：带间隔的字段（如 `RSI|60`）在某些版本可能报错。
> - **防范对策**：使用 `query_symbol.py` 进行稳定单股查询，或不使用 interval 参数。
>
> ### 4. 字段与市场不匹配
> - **坑位表现**：某些字段只存在于特定市场类型。
> - **防范对策**：使用 `discover_fields.py` 搜索确认字段存在于目标市场。
>
> ### 5. TradingView API 限流
> - **坑位表现**：高频请求时收到 429 错误。
> - **防范对策**：请求间隔至少 1 秒，流式更新时设置合理间隔。
