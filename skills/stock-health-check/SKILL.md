---
name: stock-health-check
description: >
  Use when user asks about comprehensive technical analysis, stock health check,
  diagnostic report, or overall score/rating for a stock. Generates a full-scope
  technical analysis report covering 9 core indicators (MA, MACD, RSI, KDJ, BOLL,
  OBV, ATR, SAR, Volume) with actionable recommendations.
version: 1.2.0
author: 猎风者
dependency:
  python:
    - pandas>=2.0.0
  system: []
  env_vars: []
  internal:
    - invest_core.indicator_pipeline
    - invest_core.data_utils.symbol
  api:
    - qt.gtimg.cn (腾讯财经 - K线数据主源)
metadata:
  hermes:
    tags: [stock, technical-analysis, health-check, indicators, diagnostics]
    related_skills: [stock-indicators-lake, stock-daily-review]
  last_updated: 2026-05-26
disable-model-invocation: true
---

# stock-health-check 投资全能体检看板 (九剑合一)

该技能是猎风者投资分析套件的终极版本。它整合了成交量、MACD、RSI、MA/EMA、KDJ、BOLL、OBV、ATR 和 SAR 九大核心指标，并由智能引擎自动出具诊断报告。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
uv run python -c "import pandas; print('✅ 环境就绪')"

# 2. 验证 core 核心模块是否存在
uv run python -c "from invest_core.indicator_pipeline import *; from invest_core.data_utils.symbol import *; print('✅ core 模块就绪')"

# 3. 运行技能级 preflight 校验
uv run python skills/stock-health-check/scripts/validate_health_check.py \
  --symbol 600519 \
  --market AUTO \
  --period day \
  --limit 5

# 4. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **完整性** | 必须包含九大指标数据和综合评分（趋势、动能、超买超卖、反转、波动） |
| **评分逻辑** | 基于 5 个维度打分，输出 -5 到 +5 的综合得分 |
| **操作建议** | 根据得分输出「强烈看多/偏向乐观/观望/偏向悲观/强烈看空」 |
| **风控位** | 必须输出建议的止损位（买入价 - 2*ATR） |
| **双通道输出** | 默认同时输出可读表格和标准 JSON，便于人工阅读与后续程序复用 |
| **异常处理** | 若数据不足，应给出明确提示而非输出 NaN |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| ModuleNotFoundError: invest_core.* | 1. 确认已执行 `uv sync --extra all`<br>2. 使用仓库 uv 环境运行 | 改用 `uv run --project ~/projects/agent-skills python ...` |
| MA/指标列全为 NaN | 1. 检查股票代码是否正确<br>2. 确认市场类型 | 腾讯财经部分美股代码数据不全，尝试换用港股代码 |
| 数据获取失败 | 检查网络连接和 API 可用性 | 脚本内置重试机制，等待后重试 |

---

## 核心价值

- **一键体检**：无需逐一运行指标，一次调用获取股票的全方位技术面数据。
- **多维度交叉验证**：从趋势、动能、能量、波动率和风控五个维度交叉分析。
- **智能诊断**：自动计算得分，给出明确操作建议。
- **动态风控**：基于 ATR 自动给出建议的止损参考位。

---

## 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `symbol` | string | 是 | - | 股票代码（如 `600519`, `AAPL`, `00700`） |
| `--market` | string | 否 | AUTO | 市场类型 (`CN`, `HK`, `US`, `AUTO`) |
| `--period` | string | 否 | day | K 线周期 (`day`, `week`, `month`) |
| `--limit` | int | 否 | 5 | 展示最近几天的对比快照 |
| `--json-only` | flag | 否 | false | 只输出标准 JSON，不输出表格和点评 |
| `--table-only` | flag | 否 | false | 只输出表格和点评，不输出 JSON |

---

## 调用示例

### 方式一：对贵州茅台进行全方位技术分析
```bash
uv run python skills/stock-health-check/scripts/fetch_all.py 600519
```

### 方式二：获取英伟达的周线级别大趋势分析
```bash
uv run python skills/stock-health-check/scripts/fetch_all.py NVDA --period week
```

### 方式三：快速查看腾讯控股最近 3 天的各项指标异动
```bash
uv run python skills/stock-health-check/scripts/fetch_all.py 00700 --market HK --limit 3
```

### 方式四：批量巡检一组 A 股代码
```bash
uv run python skills/stock-health-check/batch_run.py
```

### 方式五：只输出标准 JSON，便于下游脚本消费
```bash
uv run python skills/stock-health-check/scripts/fetch_all.py 600519 --json-only
```

### 方式六：只输出表格和点评，适合纯人工阅读
```bash
uv run python skills/stock-health-check/scripts/fetch_all.py 600519 --table-only
```

---

## Output Contract

`fetch_all.py` 现在支持三种输出模式：

1. 默认模式：同时输出 `table` channel 和 `json` channel
2. `--json-only`：只输出标准 JSON payload
3. `--table-only`：只输出表格和综合点评

JSON payload 的核心结构如下：

```json
{
  "schema_version": "1.0",
  "meta": {
    "symbol": "600519",
    "market": "CN",
    "period": "day",
    "limit": 5
  },
  "summary": {
    "score": 3,
    "advice": "🌟 强烈看多",
    "suggested_stop_loss": 10.2,
    "reasons": [
      "✅ 股价在 20 日线之上，中期趋势向上"
    ]
  },
  "records": [
    {
      "Date": "2024-01-02",
      "Close": 12.0,
      "MACD": 0.2,
      "RSI6": 55.0,
      "ATR": 0.9,
      "SAR_Trend": "向上(持股)"
    }
  ]
}
```

调用方如果需要稳定复用结果，优先使用 `--json-only`。

---

## 诊断逻辑

| 维度 | 指标 | 得分规则 |
|------|------|---------|
| **趋势** | 股价 vs MA20 | 在MA20之上 +1，反之 -1 |
| **动能** | MACD 红绿柱 | 红柱 +1（若增长额外确认），绿柱 -1 |
| **超买超卖** | RSI6 / KDJ.J | RSI6>80 或 J>100 提示风险，RSI6<20 或 J<0 提示机会 |
| **反转** | SAR Trend | 持股 +1，持币 -1 |
| **波动** | 布林带 | 配合其他指标综合判断 |

### 操作建议

| 得分范围 | 建议 |
|---------|------|
| ≥ 3 | 🌟 强烈看多 |
| 1 ~ 2 | 👍 偏向乐观 |
| 0 | 😐 观望 |
| -1 ~ -2 | 👎 偏向悲观 |
| ≤ -3 | 💀 强烈看空 |

---

## 数据依赖

> 本技能通过 `invest_core.indicator_pipeline` 统一拉取 K 线并批量计算指标。

| 依赖模块 | 提供字段 |
|---------|---------|
| `invest_core.indicator_pipeline` | 统一处理市场推断、预热样本量、批量指标计算 |
| `invest_core.indicators.ma` | MA5 / MA20 |
| `invest_core.indicators.macd` | DIF / DEA / MACD |
| `invest_core.indicators.rsi` | RSI6 |
| `invest_core.indicators.kdj` | K / D / J |
| `invest_core.indicators.boll` | BOLL_UP / BOLL_DN |
| `invest_core.indicators.obv` | OBV(万) |
| `invest_core.indicators.atr` | ATR（用于风控止损位） |
| `invest_core.indicators.sar` | SAR / Trend（持股/持币信号） |

---

## Minimal Eval Suite

Use `references/minimal-eval-suite.md` as the regression source of truth for this skill.

Run the full minimal suite after changing `SKILL.md`, `scripts/fetch_all.py`, or `batch_run.py`:

```bash
uv run python skills/stock-health-check/scripts/run_health_check_eval.py
```

Run a preflight check before real analysis runs:

```bash
uv run python skills/stock-health-check/scripts/validate_health_check.py \
  --symbol 600519 \
  --market AUTO \
  --period day \
  --limit 5
```

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. 美股接口数据不完整
> - **坑位表现**：腾讯财经接口对部分美股代码（如 BIDU）仅返回首日+最新日两条K线，导致 MA 计算失败（输出 NaN）。
> - **防范对策**：遇到 MA 列全为 NaN 时，应切换到对应港股代码（如 9888 替代 BIDU）重新计算。
>
> ### 2. 指标数据不足导致诊断失准
> - **坑位表现**：limit 参数设置过小（如 limit=1）时，只有最新一天数据，无法进行跨日对比分析。
> - **防范对策**：建议 limit 至少设置为 5，以获取足够的对比样本进行趋势判断。
>
> ### 3. 止损位计算依赖 ATR
> - **坑位表现**：如果 ATR 计算失败（新上市股票数据不足），止损位将显示为异常值。
> - **防范对策**：对于新上市或数据不足的股票，忽略风控位输出，仅参考评分和建议。
