---
name: stock-technical-strategy-engine
description: >
  Use when the user asks for rule-based stock technical strategy planning,
  buy/hold/sell execution zones, MA5/MA20 setup, double bottom/top, MACD
  divergence, or volume-price strategy review for a stock or holding. Do NOT use
  for portfolio P&L bookkeeping, pure news scraping, fundamental deep-dive, or
  intraday T+0 monitoring.
version: 1.0.0
author: 猎风者
dependency:
  python:
    - pandas>=2.0.0
  system: []
  env_vars: []
  internal:
    - invest_core.indicator_pipeline
    - invest_core.data_utils.symbol
metadata:
  hermes:
    tags: [stock, technical-strategy, ma, macd, divergence, volume-price]
    related_skills: [stock-health-check, stock-daytime-scanner, stock-portfolio-ledger]
  last_updated: 2026-05-26
disable-model-invocation: true
---

# stock-technical-strategy-engine

## Use This Skill When

- 用户要的不是“指标体检”，而是“基于技术规则给出操作计划”
- 用户明确提到 `520策略`、`双底`、`双顶`、`背离`、`放量突破`、`放量滞涨`、`缩量回踩`
- 用户需要 `买入 / 持有 / 卖出 / 观察` 结论，以及 `入场区间 / 止损区间 / 目标区间 / 盈亏比`
- 用户想先做第一层技术面策略判断，再把结果交给上游的消息面或策略汇总技能

## Do NOT Use This Skill When

- 用户只想看 `持仓账单 / 盈亏对账`，改用 `stock-portfolio-ledger`
- 用户只想做 `盘中做T / 5分钟盯盘 / T+0 信号扫描`，改用 `stock-daytime-scanner`
- 用户只想看 `综合技术体检评分`，改用 `stock-health-check`
- 用户主要要的是 `新闻、公告、事件催化、基本面研报`

## First Version Scope

第一版只覆盖 8 个策略模板：

- `strategy-520-pullback`
- `double-bottom-breakout`
- `double-top-breakdown`
- `macd-bullish-divergence`
- `macd-bearish-divergence`
- `volume-breakout`
- `volume-stagnation`
- `low-volume-pullback`

本轮已补充 5 个高价值模板：

- `platform-breakout`
- `low-volume-new-high`
- `hammer-reversal`
- `support-breakdown`
- `bullish-engulfing-reversal`

模板定义、触发条件和失效条件见 [strategy-templates.md](references/strategy-templates.md)。

## 实现架构

- 主入口脚本：`scripts/strategy_engine.py`
- 模板目录：`scripts/templates/`
- 轻量注册表：`scripts/templates/registry.py`

模板按类别拆分，当前包含：

- `trend_templates.py`
- `pattern_templates.py`
- `momentum_templates.py`
- `volume_price_templates.py`

新增策略时优先遵循以下流程：

1. 在对应类别文件里新增 `detect_xxx()` 模板函数
2. 在 `registry.py` 中登记 `name / category / bias / detector / market / period / enabled_by_default`
3. 补充 `test_strategy_engine.py` 或新增对应回归用例
4. 视需要补充 `minimal-scenarios.json` 与 `strategy-templates.md`

注册表字段约定：

- `market`: 该模板默认适用的市场集合，例如 `("CN", "HK", "US")`
- `period`: 该模板默认适用的周期集合，例如 `("day", "week", "month")`
- `enabled_by_default`: 是否在默认装配中启用，方便后续做模板灰度、分市场开关和按周期筛选

## Preflight

在运行真实分析前，先验证环境与参数：

```bash
uv run python skills/stock-technical-strategy-engine/scripts/validate_strategy_engine.py \
  --symbol 600519 \
  --market CN \
  --period day \
  --limit 120 \
  --risk-reward-min 1.5
```

如果校验失败，停止执行并返回失败原因，不要继续编造策略结论。

## Workflow

- Step 1: 明确分析对象
  - 默认分析单只股票
  - 如果用户给的是持仓列表，先拆成逐标的分析
- Step 2: 获取数据
  - 默认使用 `day` 周期和 `120` 条样本
  - 如果用户提供离线数据或评测 fixture，优先使用离线输入
- Step 3: 运行策略引擎
  - 使用 `strategy_engine.py`
  - 先补足 `MA5 / MA20 / DIF / DEA / MACD / ATR`
  - 再依次执行当前已注册的全部模板检测
- Step 4: 汇总为结构化结论
  - 输出 `decision`
  - 输出命中的模板、证据和风险收益区间
- Step 5: 验证结果是否可执行
  - 若 `matched_count == 0`，输出 `hold` 或 `watch`
  - 若买卖模板同时共振，输出 `watch`，不要强行给单边建议

## Commands

### 真实股票分析

```bash
uv run python skills/stock-technical-strategy-engine/scripts/strategy_engine.py \
  --symbol 600519 \
  --market CN \
  --period day \
  --limit 120 \
  --json-only
```

### 离线 fixture 分析

```bash
uv run python skills/stock-technical-strategy-engine/scripts/strategy_engine.py \
  --symbol 600519 \
  --market CN \
  --input-json skills/stock-technical-strategy-engine/scripts/fixtures/strategy-520-pullback.json \
  --json-only
```

### 持仓批量扫描

```bash
uv run python skills/stock-technical-strategy-engine/scripts/strategy_engine.py \
  --portfolio ~/.local/share/agent-skills/invest/portfolio.json \
  --market CN \
  --period day \
  --limit 120 \
  --json-only
```

### 运行最小评测集

```bash
uv run python skills/stock-technical-strategy-engine/scripts/run_strategy_engine_eval.py
```

## Input Contract

- `symbol: string`
  - 股票代码，例如 `600519`、`00700`、`NVDA`
- `portfolio?: string`
  - 持仓文件路径，例如 `~/.local/share/agent-skills/invest/portfolio.json`
- `market: AUTO | CN | HK | US`
  - 默认 `AUTO`
- `period: day | week | month`
  - 第一版默认 `day`
- `limit: int`
  - 默认 `120`，必须大于 `0`
- `input_json?: string`
  - 离线输入文件路径，仅用于评测或脱网分析
- `symbol | portfolio | input_json`
  - 三者至少提供一个

## Output Contract

脚本输出 JSON 时必须满足：

### 单票模式

```json
{
  "meta": {
    "symbol": "600519",
    "market": "CN",
    "records": 120,
    "templates": ["strategy-520-pullback"]
  },
  "summary": {
    "decision": "buy",
    "matched_count": 2,
    "bias_count": {
      "buy": 2,
      "sell": 0
    },
    "entry_range": [10.1, 10.4],
    "stop_loss_range": [9.5, 9.8],
    "target_range": [11.2, 11.8],
    "risk_reward": 1.67
  },
  "matches": [
    {
      "template": "strategy-520-pullback",
      "matched": true,
      "bias": "buy",
      "reason": "MA5 上穿并站稳 MA20，最新收盘回踩 MA5 附近。",
      "evidence": {
        "close": 10.55
      }
    }
  ]
}
```

### 持仓批量模式

- 顶层字段必须包含：
  - `meta.portfolio_path`
  - `meta.market_filter`
  - `meta.period`
  - `meta.limit`
  - `summary.total`
  - `summary.analyzed`
  - `summary.no_data`
  - `summary.decision_count`
  - `results`
- `results` 每个元素至少包含：
  - `symbol`
  - `name`
  - `market`
  - `decision`
  - `matched_count`
  - `matched_templates`

## On Failure

- 数据为空：返回 `未获取到有效的策略分析数据。`，并终止
- 缺字段：返回 `DataFrame must contain Close column.` 或对应字段错误，不继续分析
- 参数非法：在 CLI 解析阶段直接失败
- 买卖模板同时成立：输出 `watch`，不要伪造高置信度单边结论

## Acceptance Criteria

- 至少能稳定识别 8 个模板中的命中场景
- 输出必须包含 `decision / matched_count / entry_range / stop_loss_range / target_range / risk_reward`
- 允许 `hold` 或 `watch`，不要求每次都给买卖信号
- 评测与测试必须可离线运行，不依赖真实网络

## Minimal Eval Suite

最小评测集说明见 [minimal-eval-suite.md](references/minimal-eval-suite.md)。

每次修改以下文件后，都运行回归：

- `SKILL.md`
- `scripts/strategy_engine.py`
- `scripts/validate_strategy_engine.py`
- `scripts/run_strategy_engine_eval.py`

## Pitfalls

- `坑 1：把它当成 stock-health-check 的替代品`
  - 表现：只想看综合评分，却调用了策略引擎
  - 修复：当用户只问“体检”“评分”“九大指标”时，改用 `stock-health-check`

- `坑 2：把盘中做T和日线策略混在一起`
  - 表现：用户问 5 分钟、反T、T+0，却调用了本技能
  - 修复：出现 `盘中 / 做T / 5分钟 / T+0 / 盯盘` 关键词时，优先 `stock-daytime-scanner`

- `坑 3：把技术策略结论包装成消息面结论`
  - 表现：没有新闻和基本面证据，却输出“因为政策催化所以买入”
  - 修复：本技能只输出技术面证据，消息面和催化交给独立技能
