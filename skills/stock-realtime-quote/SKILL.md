---
name: stock-realtime-quote
description: >
  Use when user asks for real-time stock price, current price, latest quote, quick
  market watch, or needs to monitor price changes for specific symbols. Lightweight
  real-time quote fetcher supporting A-shares, Hong Kong stocks, and US stocks.
version: 2.5.0
author: 猎风者
dependency:
  python:
    - pandas>=2.0.0
    - requests
  system: []
  env_vars: []
  internal:
    - invest_core.portfolio_ledger
    - invest_core.data_fetcher.tencent_quote
    - invest_core.data_fetcher.tencent_fund
metadata:
  hermes:
    tags: [stock, realtime, quote, price, market-watch, monitoring]
    related_skills: [stock-portfolio-ledger, stock-daily-review, stock-market-sentiment]
  last_updated: 2026-05-26
---

# stock-realtime-quote 实时行情获取技能

轻量级的财经信息抓取工具，支持快速盯盘、板块异动监控及特定标的信息提取。作为 `invest_core.portfolio_ledger` 实时行情能力的薄封装，提供面向用户的快速报价入口。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
uv run python -c "import pandas; import requests; print('✅ 环境就绪')"

# 2. 验证 core 核心模块是否存在
uv run python -c "from invest_core.portfolio_ledger import *; from invest_core.data_fetcher.tencent_quote import *; from invest_core.data_fetcher.tencent_fund import *; print('✅ core 模块就绪')"

# 3. 运行技能级 preflight 校验
uv run python skills/stock-realtime-quote/scripts/validate_stock_realtime_quote.py \
  600519 AAPL --market AUTO

# 4. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **数据时效性** | 必须返回最新的实时价格（非缓存） |
| **多市场支持** | 必须支持 A股、港股、美股、基金 |
| **容错性** | 单条数据解析失败不影响其他标的返回 |
| **格式正确** | 价格保留 2 位小数，涨跌幅保留 2 位小数 |
| **JSON 契约稳定** | 默认输出后必须附带 `schema_version / meta / summary / records` 结构化 JSON |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| ModuleNotFoundError: invest_core.* | 1. 确认已执行 `uv sync --extra all`<br>2. 使用仓库 uv 环境运行 | 改用 `uv run --project ~/projects/agent-skills python ...` |
| 网络超时 | 检查网络连接 | 使用 `--timeout` 增加超时时间 |
| 部分标的无数据 | 检查股票代码是否正确 | 确认 symbol 格式正确 |
| API 限流 | 检查请求频率 | 脚本内置限流保护，等待后重试 |

---

## 稳定性保障

- ✅ **重试机制** - 指数退避重试（3次）
- ✅ **限流保护** - 防止高频请求被封禁
- ✅ **熔断器** - 连续失败后自动熔断
- ✅ **SSL 验证** - 保持 SSL 证书验证（安全）
- ✅ **容错解析** - 单条数据解析失败不影响整体
- ✅ **多市场分组查询** - 按 CN/HK/US/FUND 分组调用 core，避免混合持仓误查

---

## 核心功能

- **实时盯盘** - 快速获取指定标的的最新价格
- **多市场支持** - A 股、港股、美股、基金
- **持仓集成** - 支持从 portfolio.json 读取持仓
- **批量查询** - 一次查询多只股票
- **双通道输出** - 默认输出终端表格 + 标准 JSON，兼顾人工查看和脚本复用

---

## 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `symbols` | string[] | 条件 | - | 股票代码列表（如 `600519 BABA 00700`） |
| `--market` | string | 否 | CN | 市场类型 (`CN`, `HK`, `US`, `FUND`, `AUTO`) |
| `--portfolio` | string | 否 | - | 持仓文件路径 (JSON) |
| `--json-only` | flag | 否 | false | 仅输出标准 JSON |
| `--table-only` | flag | 否 | false | 仅输出终端表格 |
| `--json` | flag | 否 | false | `--json-only` 的兼容别名 |
| `--raw` | flag | 否 | false | 原始 DataFrame 输出 |
| `--timeout` | int | 否 | 30 | 请求超时时间（秒） |

---

## 调用示例

### 基本查询

```bash
# 查询单只股票
uv run python skills/stock-realtime-quote/scripts/fetch_prices.py 600519

# 查询多只股票
uv run python skills/stock-realtime-quote/scripts/fetch_prices.py 600519 BABA 00700

# 查询港股
uv run python skills/stock-realtime-quote/scripts/fetch_prices.py 00700 --market HK

# 查询美股
uv run python skills/stock-realtime-quote/scripts/fetch_prices.py AAPL --market US
```

### 高级用法

```bash
# 自动识别多市场股票代码
uv run python skills/stock-realtime-quote/scripts/fetch_prices.py 600519 00700 AAPL --market AUTO

# 从持仓文件查询
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/stock-realtime-quote/scripts/fetch_prices.py --portfolio ~/.local/share/agent-skills/invest/portfolio.json

# JSON-only 输出（推荐用于 cron / 脚本调用）
uv run python skills/stock-realtime-quote/scripts/fetch_prices.py 600519 --json-only

# 仅输出终端表格
uv run python skills/stock-realtime-quote/scripts/fetch_prices.py 600519 --table-only

# 增加超时时间
uv run python skills/stock-realtime-quote/scripts/fetch_prices.py 600519 --timeout 60
```

---

## 执行前提

推荐从任意工作目录使用 `--project` 显式指向仓库根目录（默认 `~/projects/agent-skills`，可按实际检出目录调整）：

```bash
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/stock-realtime-quote/scripts/fetch_prices.py 600519
```

若当前工作目录已在仓库根目录，也可直接简写为 `uv run python skills/stock-realtime-quote/scripts/fetch_prices.py ...`。`VIRTUAL_ENV` 不匹配的 warning 可忽略。

---

## 数据依赖

| 依赖 | 用途 |
|------|------|
| `invest_core.portfolio_ledger` | 持仓标准化与批量行情分组查询 |
| `invest_core.data_fetcher.tencent_quote` | 股票行情客户端 |
| `invest_core.data_fetcher.tencent_fund` | 基金行情客户端 |

---

## 输出契约

### 默认输出

- 先打印终端表格，方便快速盯盘
- 再打印 `## JSON` 和标准 JSON payload，方便下游脚本复用

### `--json-only`

- 仅输出标准 JSON payload，不打印表格

### `--table-only`

- 仅输出终端表格，不追加 `## JSON`

### `--json`

- 兼容旧调用方式，行为等价于 `--json-only`

返回结构：

```json
{
  "schema_version": "1.0",
  "meta": {
    "symbols": ["600519", "AAPL"],
    "market": "AUTO",
    "portfolio": null,
    "output_mode": "default"
  },
  "summary": {
    "row_count": 2,
    "success_count": 2,
    "error_count": 0,
    "markets": ["CN", "US"]
  },
  "records": [
    {
      "Market": "CN",
      "Symbol": "600519",
      "Name": "贵州茅台",
      "Current": 1500.0
    }
  ]
}
```

---

## 与其他技能的关系

| 技能 | 关系 | 说明 |
|------|------|------|
| `stock-portfolio-ledger` | 共享底层 | 两者共享 invest_core.portfolio_ledger，不维护独立逻辑 |
| `stock-daily-review` | 上游调用 | 复盘时调用本技能获取实时价格 |
| `stock-market-sentiment` | 互补定位 | quote 管价格，sentiment 管大盘指数 |

| 技能 | 定位 | 说明 |
|------|------|------|
| `stock-realtime-quote` | 轻量快速 | 面向"快速看报价、快速盯盘" |
| `stock-portfolio-ledger` | 重量完整 | 面向"完整持仓对账、跨市场盈亏汇总" |

---

## Minimal Eval Suite

Use `references/minimal-eval-suite.md` as the regression source of truth for this skill.

Run the full minimal suite after changing `SKILL.md` or `scripts/fetch_prices.py`:

```bash
uv run python skills/stock-realtime-quote/scripts/run_stock_realtime_quote_eval.py
```

Run a preflight check before real quote fetches:

```bash
uv run python skills/stock-realtime-quote/scripts/validate_stock_realtime_quote.py \
  600519 AAPL --market AUTO
```

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. 美股数据延迟
> - **坑位表现**：美股在非交易时段可能返回昨收价而非实时价。
> - **防范对策**：根据需求选择合适的查询时间，或使用 `--json` 查看数据时间戳。
>
> ### 2. 持仓文件路径错误
> - **坑位表现**：使用 `--portfolio` 时传入相对路径导致文件找不到。
> - **防范对策**：使用相对于项目根目录的完整路径，或确保在正确的工作目录下运行。
>
> ### 3. 批量查询数量限制
> - **坑位表现**：一次性查询过多股票可能导致 API 超时或被限流。
> - **防范对策**：分批查询，每次不超过 20 个标的。
>
> ### 4. 基金净值更新延迟
> - **坑位表现**：基金净值通常在交易日收盘后一段时间才更新，盘中可能显示旧净值。
> - **防范对策**：了解基金净值更新规则，避免在非更新时段查询。
