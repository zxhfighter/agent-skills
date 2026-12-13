---
name: stock-indicators-lake
description: >
  Use when user asks for comprehensive technical indicator data, full indicator analysis,
  stock indicator overview, multi-indicator combined analysis, or needs export data
  for backtesting. Merges 9 major indicator families (MA/MACD/RSI/KDJ/BOLL/OBV/ATR/SAR/Volume)
  into a unified wide table for quantitative analysis.
version: 1.4.0
author: OpenClaw
dependency:
  python:
    - pandas>=2.0.0
  system: []
  env_vars: []
  internal:
    - invest_core.indicator_pipeline
    - invest_core.indicators
    - invest_core.data_utils.kline_loader
  api:
    - qt.gtimg.cn (腾讯财经 - K线数据主源)
metadata:
  hermes:
    tags: [stock, technical-analysis, indicators, data-lake, backtesting, quantitative]
    related_skills: [stock-health-check, stock-daily-review, stock-deep-dive-report]
  last_updated: 2026-05-26
---

# stock-indicators-lake 全量技术指标合并大宽表技能

该技能是 OpenClaw 投资分析套件的"数据底座"。它横向合并了 9 大指标族约 24 个独立指标字段和原始 OHLCV 数据，沿着日期轴对齐，生成一张干净、无冗余的结构化大宽表。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
uv run python -c "import pandas; print('✅ 环境就绪')"

# 2. 验证 core 核心模块是否存在
uv run python -c "from invest_core.indicator_pipeline import *; from invest_core.data_utils.kline_loader import *; print('✅ core 模块就绪')"

# 3. 运行技能级 preflight 校验
uv run python skills/stock-indicators-lake/scripts/validate_indicators_lake.py \
  --symbol 600519 \
  --source api \
  --period day \
  --limit 100

# 4. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **完整性** | 必须包含 9 大指标族的所有字段，共约 24 个指标 |
| **数据对齐** | 所有指标沿日期轴对齐，无错位 |
| **精度要求** | 金额保留 2 位小数，百分比保留 2 位小数 |
| **预热处理** | 自动拉取足够历史数据进行指标预热，确保数值准确 |
| **双通道输出** | 默认同时输出表格快照和标准 JSON，便于人工阅读与下游程序复用 |
| **多数据源** | 支持 API/file/stdin 三种数据来源 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| ModuleNotFoundError: invest_core.* | 1. 确认已执行 `uv sync --extra all`<br>2. 使用仓库 uv 环境运行 | 改用 `uv run --project ~/projects/agent-skills python ...` |
| 数据获取失败 | 检查网络连接和 API 可用性 | 使用 `--limit` 减少请求数量 |
| 文件读取失败 | 检查 JSON 文件是否存在和格式正确 | 使用 `stock-historical-kline` 重新获取数据 |
| stdin 数据为空 | 检查管道输入是否正确 | 确保上游脚本输出 JSON 格式数据 |

---

## 核心设计亮点

- **统一计算管线**：通过 `invest_core.indicator_pipeline` 一次拉取 K 线、批量计算指标，不再依赖动态脚本加载。
- **清晰分层**：`core/indicators` 负责纯计算，`stock-indicators-lake` 负责编排、展示和导出。
- **鲁棒性极强**：具备全量数据拉取和日期排序对齐能力，是量化策略回测和深度分析的最佳输入源。
- **多数据源支持**：支持从 API、本地文件或标准输入读取 K 线数据。

---

## 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `symbol` | string | 条件 | - | 股票代码（如 `600519`, `AAPL`, `00700`），`--source api` 时必填 |
| `--market` | string | 否 | AUTO | 市场类型 (`CN`, `HK`, `US`, `AUTO`) |
| `--period` | string | 否 | day | K 线周期 (`day`, `week`, `month`) |
| `--limit` | int | 否 | 100 | 获取的历史记录样本数 |
| `--output` | string | 否 | - | 导出为 CSV 文件名 |
| `--source` | string | 否 | api | 数据来源 (`api`/`file`/`stdin`) |
| `--data-file` | string | 否 | - | 当 `--source file` 时，指定 JSON 文件路径 |
| `--json-only` | flag | 否 | false | 只输出标准 JSON，不输出表格快照 |
| `--table-only` | flag | 否 | false | 只输出表格快照，不输出 JSON |

---

## 调用示例

### 方式一：从 API 获取（默认）

```bash
# 获取贵州茅台最近 100 天的全量指标数据并显示快照
uv run python skills/stock-indicators-lake/scripts/merge_indicators.py 600519

# 获取英伟达最近 50 周的周线全量数据并导出为 CSV
uv run python skills/stock-indicators-lake/scripts/merge_indicators.py NVDA --period week --limit 50 --output nvda_weekly.csv

# 获取腾讯控股的全量数据
uv run python skills/stock-indicators-lake/scripts/merge_indicators.py 00700 --market HK
```

### 方式二：从本地文件读取

```bash
# 先用 historical-kline 获取数据保存为 JSON
uv run python skills/stock-historical-kline/scripts/fetch_kline.py 600519 --limit 100 --output json > kline.json

# 用 indicators-lake 计算全量指标
uv run python skills/stock-indicators-lake/scripts/merge_indicators.py --source file --data-file kline.json --limit 50
```

### 方式三：从 stdin 管道输入（供其他技能调用）

```bash
# 从 historical-kline 获取数据并传给 indicators-lake
uv run python skills/stock-historical-kline/scripts/fetch_kline.py 600519 --limit 100 --output json | \
uv run python skills/stock-indicators-lake/scripts/merge_indicators.py --source stdin --limit 50
```

### 方式四：只输出标准 JSON，便于下游程序消费

```bash
uv run python skills/stock-indicators-lake/scripts/merge_indicators.py 600519 --json-only
```

### 方式五：只输出表格快照，适合人工巡检

```bash
uv run python skills/stock-indicators-lake/scripts/merge_indicators.py 600519 --table-only
```

---

## Output Contract

`merge_indicators.py` 现在支持三种输出模式：

1. 默认模式：同时输出 `table` channel 和 `json` channel
2. `--json-only`：只输出标准 JSON payload
3. `--table-only`：只输出表格快照

JSON payload 的核心结构如下：

```json
{
  "schema_version": "1.0",
  "meta": {
    "symbol": "600519",
    "market": "CN",
    "period": "day",
    "limit": 100
  },
  "summary": {
    "row_count": 100,
    "column_count": 30,
    "indicator_columns": [
      "MA5",
      "MA10",
      "DIF"
    ]
  },
  "records": [
    {
      "Date": "2024-01-02",
      "Open": 11.0,
      "High": 13.0,
      "Low": 10.0,
      "Close": 12.0,
      "Volume": 1200.0,
      "MA5": 11.5
    }
  ]
}
```

调用方如果需要稳定复用结果，优先使用 `--json-only`。

---

## 合并涵盖指标

| 指标族 | 输出字段 | 说明 |
|--------|---------|------|
| **原始 OHLCV** | Date, Open, High, Low, Close, Volume | 基础 K 线数据 |
| **MA 均线** | MA5, MA10, MA20, MA60, MA120, MA250 | 简单移动均线 |
| **MACD** | DIF, DEA, MACD | 趋势跟踪 |
| **RSI** | RSI6, RSI12, RSI24 | 相对强弱 |
| **KDJ** | K, D, J | 随机指标 |
| **BOLL** | UP, MB, DN | 布林带 |
| **OBV** | OBV(万), OBVM(万) | 能量潮 |
| **ATR** | TR, ATR | 平均真实波幅 |
| **SAR** | SAR, Trend | 抛物线止损 |

---

## 数据依赖

> 本技能直接依赖 `invest_core.indicator_pipeline` 与 `invest_core.indicators`，默认批量计算以下指标族：

| 依赖模块 | 提供字段 |
|---------|---------|
| `invest_core.indicators.ma` | MA5, MA10, MA20, MA60, MA120, MA250 |
| `invest_core.indicators.macd` | DIF, DEA, MACD |
| `invest_core.indicators.rsi` | RSI6, RSI12, RSI24 |
| `invest_core.indicators.kdj` | K, D, J |
| `invest_core.indicators.boll` | UP, MB, DN |
| `invest_core.indicators.obv` | OBV(万), OBVM(万) |
| `invest_core.indicators.atr` | TR, ATR |
| `invest_core.indicators.sar` | SAR, Trend |

---

## Minimal Eval Suite

Use `references/minimal-eval-suite.md` as the regression source of truth for this skill.

Run the full minimal suite after changing `SKILL.md` or `scripts/merge_indicators.py`:

```bash
uv run python skills/stock-indicators-lake/scripts/run_indicators_lake_eval.py
```

Run a preflight check before real indicator-lake runs:

```bash
uv run python skills/stock-indicators-lake/scripts/validate_indicators_lake.py \
  --symbol 600519 \
  --source api \
  --period day \
  --limit 100
```

---

## 与其他技能的关系

| 技能 | 关系 | 说明 |
|------|------|------|
| `stock-health-check` | 上游数据源 | 本技能提供全量指标数据供体检使用 |
| `stock-daily-review` | 上游数据源 | 本技能提供持仓技术面异动分析 |
| `stock-deep-dive-report` | 上游数据源 | 本技能提供 K线图表数据 |
| `stock-historical-kline` | 协作技能 | 可组合使用，hist-kline 提供原始 K线，本技能计算指标 |

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. 美股接口数据不完整
> - **坑位表现**：腾讯财经接口对部分美股代码仅返回少量K线数据，导致 MA 计算失败（输出 NaN）。
> - **防范对策**：优先使用 A股或港股代码，或增加 `--limit` 参数获取更多历史数据。
>
> ### 2. 预热样本量不足导致指标不准
> - **坑位表现**：设置过小的 `--limit`（如 limit=10），导致 MA250 等长周期指标无法计算。
> - **防范对策**：根据需要的最大周期设置 limit，如需 MA250 至少设置 limit=300 以上。
>
> ### 3. 指标计算顺序导致性能问题
> - **坑位表现**：对大量股票批量计算时，速度较慢。
> - **防范对策**：`invest_core.indicator_pipeline` 已内置预热优化，按需拉取足够样本而非全量。避免重复调用，尽量批量处理。
>
> ### 4. file/stdin 数据格式不匹配
> - **坑位表现**：传入的 JSON 数据缺少必需字段（Date, Open, High, Low, Close），导致计算失败。
> - **防范对策**：使用 `stock-historical-kline` 标准的 JSON 输出格式，或确保包含所有必需字段。
