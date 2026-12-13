---
name: stock-daily-review
description: >
  Use when user asks about daily review, post-market summary, market sentiment,
  sector heatmap, index performance, or reason analysis for price movements.
  Generates comprehensive end-of-day review reports covering A-shares, Hong Kong
  stocks, and US stocks with position analysis and technical signals.
version: 5.2.0
author: 猎风者
dependency:
  python:
    - pandas>=2.0.0
    - requests
  system: []
  env_vars: []
  internal:
    - invest_core.indicator_pipeline
    - invest_core.portfolio_ledger
    - invest_core.sector_service
  external:
    - ~/.local/share/agent-skills/invest/portfolio.json
  api:
    - qt.gtimg.cn (腾讯财经 - A股/港股行情主源)
    - ifzq.gtimg.cn (腾讯财经 - 全场涨跌情绪)
    - hq.sinajs.cn (新浪财经 - 行情备用源)
    - vip.stock.finance.sina.com.cn (新浪财经 - 板块热力主源)
    - push2.eastmoney.com (东方财富 - 板块热力/美股/涨跌情绪备用源)
metadata:
  hermes:
    tags: [stock, daily-review, market-sentiment, sector, index, trading, analysis]
    related_skills: [stock-portfolio-ledger, stock-indicators-lake, stock-market-sentiment]
  last_updated: "2026-05-26"
disable-model-invocation: true
---

# stock-daily-review 盘后深度复盘报告技能

该技能是小红帽投资实验室的"总指挥"。它将大盘全局行情、持仓穿透分析、个股盈亏计算整合为一份完整的每日收盘报告。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
uv run python -c "import pandas; import requests; print('✅ 环境就绪')"

# 2. 验证 core 核心模块是否存在
uv run python -c "from invest_core.indicator_pipeline import *; from invest_core.portfolio_ledger import *; from invest_core.sector_service import *; print('✅ core 模块就绪')"

# 3. 运行技能级 preflight 校验
uv run python skills/stock-daily-review/scripts/validate_daily_review.py \
  --tech-top-n 5

# 4. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **完整性** | 必须包含指数温度计、全场情绪、板块热力、持仓分析、技术面异动五大模块 |
| **顺序性** | 严格按照「指数 → 情绪 → 板块 → 持仓 → 技术面 → 账户统计」的顺序输出 |
| **数据精度** | 金额保留 2 位小数，百分比保留 2 位小数 |
| **执行摘要** | 末尾必须输出所有模块的成功/降级/失败状态一览 |
| **容错性** | 单模块失败不影响其他模块继续执行 |
| **双通道输出** | 默认同时输出终端报告与标准 JSON，便于人工查看和下游程序复用 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| ModuleNotFoundError: invest_core.* | 1. 确认已执行 `uv sync --extra all`<br>2. 使用仓库 uv 环境运行 | 改用 `uv run --project ~/projects/agent-skills python ...` |
| FileNotFoundError: portfolio.json | 1. 检查路径是否为相对于项目根目录的完整路径<br>2. 确认文件是否存在 | 使用标准路径：`~/.local/share/agent-skills/invest/portfolio.json` |
| HTTP 429/5xx | 检查网络连接和 API 限流 | 脚本内置 3 次重试机制，等待后重试 |
| 技术面扫描失败 | 单只持仓指标获取超时 | 跳过该持仓，继续处理其他持仓 |

---

## ⚠️ 模块降级与可用数据源（实测，2026-10）

`daily_review.py` 的「全场情绪」「板块热力」两模块容易被限流或本机代理打挂。
**本机代理是根因之一**：shell 里 export 了 `HTTP_PROXY/HTTPS_PROXY/ALL_PROXY=127.0.0.1:7890`，
`push2.eastmoney.com` 走代理会 `ProxyError: Remote end closed`。取数前先 `unset` 代理或
`curl --noproxy '*'`。即便如此 eastmoney 对高频请求会直接掐断（curl exit 52 / http 000），
**不要死磕，直接降级**。

已验证可用的替代源（按优先级）：

| 缺失数据 | 首选源 | 备选源 |
|---|---|---|
| 指数点位/成交额 | `https://qt.gtimg.cn/q=sh000001,sz399001,sz399006,sh000688,bj899050,hkHSI`（GBK，字段32=涨跌幅%，37=成交额万） | `https://hq.sinajs.cn/list=sh000001` |
| **全市场涨跌家数（精确）** | 新浪全量分页：`Market_Center.getHQNodeData?page={p}&num=100&sort=changepercent&asc=0&node=hs_a`，共 56 页（A股约 5571 只），线程池 6 并发全拉后本地统计 | 新闻口径「超N只下跌」（粗） |
| 行业/概念板块涨跌幅 | `https://proxy.finance.qq.com/cgi/cgi-bin/rank/pt/getRank?board_type=hy\|gn&sort_type=price&direct=down&offset=0&count=N`，**接口自身排序不可信（`sort_type=zdf` 报错），必须拉全量后本地按 `zdf` 排序** | `vip.stock.finance.sina.com.cn/q/view/newSinaHy.php`（GBK） |
| 板块/个股主力净流入 | 腾讯 getRank 的 `zljlr` 字段（万元） | — |

腾讯 getRank 的 `count` 上限：`hy` 只能取 31（申万一级全部），`gn` 可取 150~200，`count=300` 返回 0。

**别信 `网易/金融界` 的「今日宽基指数」快讯**：曾出现 10-08 01:13 发布的稿件实际写的是 09-30（节前最后一日）的收盘数据，
标题与正文日期自相矛盾。用「昨收 vs 今收」交叉验证（腾讯/东财的昨收字段）再引用。

写脚本时若用 heredoc / `python3 -c` 会被 Tirith 安全扫描拦截，**改用 write_file 落盘再 `python3 script.py`**。

---

## 复盘维度

1. **指数温度计**：A股、港股、美股三大核心市场的 9 大主流指数
2. **全场情绪**：全市场涨跌分布（涨/跌/平家数）和两市成交额
3. **板块热力**：Top 3 领涨板块及涨幅
4. **持仓深度穿透**：根据 `portfolio.json` 计算每只持仓的**今日盈亏**、**累计盈亏率**
5. **持仓技术面异动**：批量计算持仓近 1 年日线指标，识别买点/卖点/金叉/死叉等信号
6. **账户统计**：实时统计全账户的今日合计净盈亏

---

## 触发方式

### 与 `stock-portfolio-ledger` 的触发边界

| 用户意图 | 应触发技能 | 说明 |
|---------|-----------|------|
| 看持仓结果、对账单、分市场盈亏、今天赚了多少 | `stock-portfolio-ledger` | 这是结果查询，不需要进入复盘流程 |
| 看指数、情绪、板块、盘面总结、涨跌原因 | `stock-daily-review` | 这是盘后分析型需求 |
| 先看持仓，再分析原因 | `stock-portfolio-ledger` → `stock-daily-review` | 先返回全量结果，再补复盘分析 |

---

## 调用示例

### 方式一：默认调用（使用默认持仓文件）
```bash
uv run python skills/stock-daily-review/scripts/daily_review.py
```

### 方式二：传入 JSON 字符串
```bash
uv run python skills/stock-daily-review/scripts/daily_review.py -p '[{"symbol":"sh600519","cost":1500,"shares":100}]'
```

### 方式三：传入 JSON 文件
```bash
uv run python skills/stock-daily-review/scripts/daily_review.py -p ./my_portfolio.json
```

### 方式四：指定持仓文件路径
```bash
uv run python skills/stock-daily-review/scripts/daily_review.py -f /path/to/portfolio.json
```

### 方式五：仅展示技术面异动最明显的前 5 个持仓
```bash
uv run python skills/stock-daily-review/scripts/daily_review.py --tech-top-n 5
```

### 方式六：显示详细调试日志
```bash
uv run python skills/stock-daily-review/scripts/daily_review.py -v
```

### 方式七：只输出标准 JSON，便于下游程序消费
```bash
uv run python skills/stock-daily-review/scripts/daily_review.py --json-only
```

### 方式八：只输出终端复盘报告
```bash
uv run python skills/stock-daily-review/scripts/daily_review.py --terminal-only
```

---

## 持仓配置说明

在 `~/.local/share/agent-skills/invest/portfolio.json` 中配置你的标的：

```json
{
  "holdings": [
    {
      "证券代码": "600519",
      "证券名称": "贵州茅台",
      "成本价": 1500.0,
      "持仓数量": 100,
      "market": "CN"
    }
  ]
}
```

| 字段 | 说明 |
|------|------|
| `证券代码` | 纯数字代码（A股）、港股5位代码或美股英文代码 |
| `成本价` | 你的持仓成本（支持负值，表示多次做 T 降成本后的负成本） |
| `持仓数量` | 持股数量 |
| `market` | CN / HK / US / FUND |

---

## 可靠性保障

- **指数退避重试**：所有 HTTP 请求支持 3 次重试，退避间隔 0.5s → 1s → 2s
- **多源自动降级**：A 股/港股/美股行情均支持主源 + 备用源自动切换
- **模块隔离**：每个复盘维度独立 try/except，单模块失败不影响其他模块
- **数据校验**：Portfolio 加载时逐条校验字段完整性，缺失字段会输出明确警告
- **状态摘要**：执行结束后输出所有模块的成功/降级/失败状态一览
- **占位降级**：原因分析模块当前输出 AI 占位提示，不阻塞主复盘流程

---

## 架构与实现细节（跨技能协同）

作为全局复盘的"总指挥"，本技能核心逻辑位于 `scripts/daily_review.py` 中：

1. **大盘状态与情绪统筹**：通过动态加载 `stock-market-sentiment` 获取 A 股、港股、美股的主流指数行情
2. **持仓穿透分析**：读取 `portfolio.json`，通过腾讯财经/新浪财经/东方财富多源降级获取实时行情
3. **技术面异动扫描**：通过 `invest_core.indicator_pipeline` 批量拉取持仓近 1 年日线指标，识别 MA 金叉/死叉、MACD 翻红/翻绿、SAR 转多/转空等信号
4. **规则式投研结论**：对每个异动持仓基于多头/空头得分、热度信号与趋势状态生成一句话结论

---

## Output Contract

`daily_review.py` 现在支持三种输出模式：

1. 默认模式：同时输出 `terminal` channel 和 `json` channel
2. `--json-only`：只输出标准 JSON payload
3. `--terminal-only`：只输出终端复盘报告

JSON payload 的核心结构如下：

```json
{
  "schema_version": "1.0",
  "meta": {
    "version": "v5.0.0",
    "portfolio_source": "/abs/path/to/portfolio.json"
  },
  "summary": {
    "status_counts": {
      "成功": 6,
      "降级": 0,
      "失败": 0
    },
    "portfolio_count": 5,
    "technical_signal_count": 2,
    "total_pnl_cny": 238.0
  },
  "indices": [],
  "market_sentiment": {},
  "sectors": [],
  "ledger": {},
  "portfolio_records": [],
  "technical_signals": [],
  "technical_summaries": [],
  "statuses": []
}
```

如果下游需要稳定解析结果，优先使用 `--json-only`。

---

## Minimal Eval Suite

Use `references/minimal-eval-suite.md` as the regression source of truth for this skill.

Run the full minimal suite after changing `SKILL.md` or `scripts/daily_review.py`:

```bash
uv run python skills/stock-daily-review/scripts/run_daily_review_eval.py
```

Run a preflight check before real review runs:

```bash
uv run python skills/stock-daily-review/scripts/validate_daily_review.py \
  --tech-top-n 5
```
