---
name: stock-historical-kline
description: >
  Use when user asks for historical K-line data, stock price history, daily/weekly/monthly
  price records, or needs raw OHLCV data for analysis. Fetches historical market data
  from Tencent Finance API with caching support.
version: 1.3.0
author: OpenClaw
dependency:
  python:
    - pandas>=2.0.0
    - requests
  system: []
  env_vars: []
  internal:
    - invest_core.kline_service
    - invest_core.data_utils.symbol
metadata:
  hermes:
    tags: [stock, kline, historical-data, price-history, data-source]
    related_skills: [stock-kline-echarts, stock-indicators-lake]
  last_updated: 2026-05-26
---

# stock-historical-kline 股票历史 K 线数据获取技能

本技能专注于获取历史 K 线数据，不包含可视化逻辑。是整个投资分析套件的数据底座之一，被其他技能调用。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
uv run python -c "import pandas; import requests; print('✅ 环境就绪')"

# 2. 验证 core 核心模块是否存在
uv run python -c "from invest_core.kline_service import *; from invest_core.data_utils.symbol import *; print('✅ core 模块就绪')"

# 3. 运行技能级 preflight 校验
uv run python skills/stock-historical-kline/scripts/validate_historical_kline.py \
  --symbol 600519 --market AUTO --period day --limit 30 --output text

# 4. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **数据完整性** | 必须返回 Date, Open, Close, High, Low, Volume 六个必需字段 |
| **日期排序** | 数据必须按日期升序排列 |
| **精度要求** | 价格保留 2 位小数，成交量为整数 |
| **缓存有效** | 相同参数命中缓存时直接返回，避免重复请求 |
| **JSON 契约稳定** | `--output json` 必须返回 `schema_version / meta / summary / records` 四段结构 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| 数据为空 | 1. 检查股票代码是否正确<br>2. 检查市场类型 | 确认 symbol 格式正确（A股纯数字、美股字母代码） |
| 缓存过期 | 检查缓存文件是否过期 | 使用 `--no-cache` 强制回源 |
| 美股数据不全 | 检查是否为美股代码 | 腾讯API对美股仅返回最近2个交易日，需换数据源 |

---

## 核心功能

- **数据获取** - 从腾讯财经 API 拉取历史 K 线数据
- **多周期支持** - 支持日线、周线、月线
- **多市场支持** - A 股、港股、美股
- **复权支持** - 前复权(qfq)、后复权(hfq)、不复权
- **共享缓存** - 在 `invest_core.kline_service` 调用链路上对相同参数的历史 K 线结果做本地文件缓存
- **智能 TTL** - 按市场、周期和交易时段动态调整缓存有效期

---

## 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `symbol` | string | 是 | - | 股票代码（如 `600519`, `AAPL`, `00700`） |
| `--market` | string | 否 | AUTO | 市场类型 (`CN`, `HK`, `US`, `AUTO`) |
| `--period` | string | 否 | day | K 线周期 (`day`, `week`, `month`) |
| `--limit` | int | 否 | 30 | 获取的历史数据点数 |
| `--fq` | string | 否 | qfq | 复权类型 (`qfq`, `hfq`, 空字符串) |
| `--output` | string | 否 | text | 输出格式 (`text`, `json`) |
| `--no-cache` | flag | 否 | false | 禁用本地文件缓存 |
| `--cache-ttl` | int | 否 | `None` | 缓存有效期（秒），为空时沿用 core 默认 TTL |

---

## 调用示例

### CLI 调用

```bash
# 获取贵州茅台日线数据（默认前复权）
uv run python skills/stock-historical-kline/scripts/fetch_kline.py 600519

# 获取美股英伟达周线数据
uv run python skills/stock-historical-kline/scripts/fetch_kline.py NVDA --market US --period week

# JSON 格式输出（标准契约）
uv run python skills/stock-historical-kline/scripts/fetch_kline.py 600519 --output json

# 获取后复权数据
uv run python skills/stock-historical-kline/scripts/fetch_kline.py 600519 --fq hfq

# 禁用缓存强制回源
uv run python skills/stock-historical-kline/scripts/fetch_kline.py 600519 --no-cache
```

### Python 调用

```python
from fetch_kline import fetch_kline_data, infer_market

# 方式一：自动推断市场
df = fetch_kline_data("600519", "CN", period="day", limit=30)

# 方式二：指定市场
df = fetch_kline_data("AAPL", "US", period="week", limit=50)

# 方式三：获取 DataFrame 后自行复用
df = fetch_kline_data("00700", "HK", period="day", limit=100)
records = df.to_dict(orient="records")
```

---

## 输出契约

### `--output text`

- 终端表格，适合人工快速查看最近一段历史 K 线

### `--output json`

返回稳定 JSON payload：

```json
{
  "schema_version": "1.0",
  "meta": {
    "symbol": "600519",
    "requested_market": "AUTO",
    "resolved_market": "CN",
    "period": "day",
    "limit": 30,
    "fq": "qfq",
    "use_cache": true,
    "cache_ttl": null
  },
  "summary": {
    "row_count": 30,
    "columns": ["Date", "Open", "Close", "High", "Low", "Volume"],
    "date_range": {
      "start": "2026-04-15",
      "end": "2026-05-26"
    }
  },
  "records": [
    {
      "Date": "2026-05-26",
      "Open": 1500.0,
      "Close": 1512.0,
      "High": 1520.0,
      "Low": 1498.0,
      "Volume": 1234567
    }
  ]
}
```

错误时保持机器可消费结构，顶层返回 `error` 字段：

```json
{
  "schema_version": "1.0",
  "meta": {
    "symbol": "INVALID",
    "requested_market": "US",
    "resolved_market": "US",
    "period": "day",
    "limit": 30,
    "fq": "qfq",
    "use_cache": false,
    "cache_ttl": null
  },
  "error": "Invalid symbol"
}
```

---

## 数据字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `Date` | string | K 线日期 (格式: `YYYY-MM-DD`) |
| `Open` | float | 开盘价 |
| `Close` | float | 收盘价 |
| `High` | float | 最高价 |
| `Low` | float | 最低价 |
| `Volume` | float | 成交量 |

---

## 缓存机制

- 缓存键：`symbol + market + period + limit + fq`
- 缓存目录：由 `INVEST_CACHE_DIR` / `invest_core.config`（兼容旧 `OPENCLAW_CACHE_DIR`） 控制
- 智能 TTL：
  - 日线盘中：短 TTL
  - 日线收盘后：中 TTL
  - 非交易日：长 TTL
  - 周线/月线：更长缓存
- 强制刷新：使用 `--no-cache` 或设置更短的 `--cache-ttl`

---

## 与其他技能的关系

| 技能 | 关系 | 说明 |
|------|------|------|
| `stock-kline-echarts` | 下游消费者 | echarts 调用本技能获取原始数据后渲染图表 |
| `stock-indicators-lake` | 下游消费者 | 指标计算调用本技能获取 K 线数据 |
| `stock-deep-dive-report` | 下游消费者 | 报告生成调用本技能获取 K 线可视化数据 |

---

## Minimal Eval Suite

Use `references/minimal-eval-suite.md` as the regression source of truth for this skill.

Run the full minimal suite after changing `SKILL.md` or `scripts/fetch_kline.py`:

```bash
uv run python skills/stock-historical-kline/scripts/run_historical_kline_eval.py
```

The suite currently covers:

- `test_fetch_kline.py`
- `test_validate_historical_kline.py`
- `test_run_historical_kline_eval.py`

Run a preflight check before real data fetches:

```bash
uv run python skills/stock-historical-kline/scripts/validate_historical_kline.py \
  --symbol 600519 --market AUTO --period day --limit 30 --output text
```

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. 美股数据不完整
> - **坑位表现**：腾讯 API 对美股仅返回最近 2 个交易日数据，无法获取完整历史 K 线。
> - **防范对策**：如需更长历史区间，请改用其他数据源预先落盘，再由下游技能读取本地数据，不要假设本脚本能补齐美股长历史。
>
> ### 2. 缓存导致数据过期
> - **坑位表现**：盘中获取的数据被缓存后，再次请求返回的是缓存的旧数据。
> - **防范对策**：盘中获取最新数据时使用 `--no-cache` 或 `--cache-ttl 60`。
>
> ### 3. 复权方式影响历史数据
> - **坑位表现**：使用前复权(qfq)时，早期股价会被拉伸，影响技术指标计算。
> - **防范对策**：技术指标计算建议使用不复权数据，仅展示时使用复权数据。
>
> ### 4. limit 参数含义
> - **坑位表现**：limit 是请求的数据点数，不是日期范围，可能因停牌导致日期跨度不确定。
> - **防范对策**：根据需要的交易日数量适当增加 limit 预留停牌天数。
