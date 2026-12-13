---
name: stock-portfolio-ledger
description: >
  Use when user asks about stock portfolio, holdings, P&L, account reconciliation,
  or today's earnings. Generates a comprehensive cross-market holding statement
  covering A-shares, Hong Kong stocks, US stocks, and funds with unified profit/loss accounting.
version: 1.5.0
author: 猎风者
dependency:
  python:
    - pandas>=2.0.0
    - requests
  system: []
  env_vars: []
  internal:
    - invest_core.portfolio_ledger
    - invest_core.trading_calendar
metadata:
  hermes:
    tags: [stock, portfolio, finance, trading, pnl, holdings]
    related_skills: [stock-indicators-lake, stock-daily-review]
  last_updated: "2026-10-11"
---

# stock-portfolio-ledger (持仓对账单)

本技能用于展示全市场最新时刻的持仓对账明细单。该技能是 `invest_core.portfolio_ledger` 的完整账单输出入口，支持跨市场的持仓标准化与批量行情对账。

## ⚠️ 持仓来源：gist 是唯一真实来源，本地只是快照

持仓清单由用户在 GitHub Gist 手工维护，`~/.local/share/agent-skills/invest/portfolio.json`（可通过 `INVEST_DATA_DIR` 覆盖）**只是它的快照**。
本地快照不允许作为真相使用——历史上它曾落后 gist 4 个半月而无人察觉。

**同步已内建**：`invest_core.portfolio_ledger.build_ledger_data()` 在每次出账前先同步一次，
并把「用的是哪一版持仓」打到 **stderr**：

```
🔄 持仓快照已与 gist 对齐：✅ 本地已是最新，无需写入。
📌 持仓快照 last_updated=2026-10-11 13:30（0.6 小时前），共 12 条
```

- 启用远端 Gist 同步：在仓库根 `.env` 或环境变量中配置 `PORTFOLIO_GIST_ID`（及可选 `PORTFOLIO_GIST_USER` / `PORTFOLIO_GIST_FILENAME`）；未配置时自动跳过远端同步并直接使用本地快照。
- 快照超过 **72 小时**未更新 → 打 `⚠️ 持仓快照已 N 天未更新`（账单可能是旧持仓）。
- gist 同步失败 → **不中断出账**，但明确告警「本次仍使用本地快照」。
- 跳过同步：`--no-sync`（离线/调试），或环境变量 `PORTFOLIO_NO_SYNC=1`（单元测试用它禁止触网）。
- 同步脚本缺失时可用 `PORTFOLIO_SYNC_SCRIPT=<path>` 指定。

### 输出通道约定（改动过，注意）

**stdout 只承载对账单本身，所有诊断信息走 stderr。** 这样：

```bash
# ✅ 现在可以这样用，`--json` 文件是干净可解析的 JSON
uv run python skills/stock-portfolio-ledger/scripts/ledger.py --portfolio ... --json 2>/dev/null > ledger.json
# 想看诊断（同步结果、快照年龄、汇率降级告警）就保留 stderr：
... --json 2>&1 >/dev/null
```

历史坑：告警原先打在 stdout，按文档写的 `2>/dev/null` 根本挡不住，JSON 文件头被污染、
`json.load` 直接报 `Expecting value: line 1 column 1`。看到旧文档说「用 2>/dev/null 隔离 stderr」时，
它当时描述的现象在 stdout —— 现在两边一致了。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
uv run python -c "import pandas; import requests; import zoneinfo; print('✅ 环境就绪')"

# 2. 验证 core 核心模块是否存在
uv run python -c "from invest_core.portfolio_ledger import *; from invest_core.trading_calendar import *; print('✅ core 模块就绪')"

# 3. 验证持仓文件是否存在（关键！）
ls -la ~/.local/share/agent-skills/invest/portfolio.json

# 4. 运行技能级 preflight 校验
uv run python skills/stock-portfolio-ledger/scripts/validate_ledger.py \
  --portfolio ~/.local/share/agent-skills/invest/portfolio.json

# 5. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 输出原则

> [!IMPORTANT]
> - **必须返回完整对账单**：不允许自行将输出压缩为 Top N、代表性持仓或摘要版结果。
> - **逐条展示无遗漏**：只要脚本返回了某个市场的持仓列表，就必须把该市场下的全部持仓逐条展示出来，严禁使用"其余持仓略"等摘要表达。
> - **输出市场顺序**：固定为 **全市场汇总 → A股对账单 → 港股对账单 → 美股对账单 → 基金对账单**。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **完整性** | 显示所有被过滤规则允许的市场，每个市场下的所有持仓必须逐条展示 |
| **顺序性** | 严格按照「全市场汇总 → A股 → 港股 → 美股 → 基金」的顺序输出 |
| **数据精度** | 金额保留 2 位小数，百分比保留 2 位小数 |
| **市场标识** | 美股必须标注「（隔夜）」或「（实时）」状态 |
| **无遗漏** | 禁止使用「其余略」等摘要表达，所有持仓必须完整呈现 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| FileNotFoundError: portfolio.json | 1. 检查路径是否正确<br>2. 确认文件是否存在 | 使用标准路径：`~/.local/share/agent-skills/invest/portfolio.json` |
| ModuleNotFoundError: invest_core.portfolio_ledger | 1. 确认已执行 `uv sync --extra all`<br>2. 使用仓库 uv 环境运行 | 改用 `uv run --project ~/projects/agent-skills python ...` |
| 汇率获取超时 | 检查网络连接 | 使用 `--usd-cny` 和 `--hkd-cny` 手动指定汇率 |
| 部分市场数据缺失 | 检查当前交易时间 | 使用 `--force-market CN,HK,US,FUND` 强行展示全部市场 |

---

## 核心参数说明

- `--portfolio` (必填): 底仓文件 `portfolio.json` 的路径（绝对或相对于项目根目录）。
- `--json` (可选): 以标准 JSON 结构输出完整数据，便于二次处理。
- `--force-market` (可选): 强行覆盖时间段限制，显示指定市场（如 `CN,HK,US,FUND`）。
- `--usd-cny` (可选): 手动指定美元兑人民币汇率（不使用外网 API 实时抓取）。
- `--hkd-cny` (可选): 手动指定港币兑人民币汇率（不使用外网 API 实时抓取）。

---

## 交易时间过滤与显示规则（基于北京时间）

由于不同市场的交易时间以及基金净值清算时间存在差异，技能在默认情况下采用以下过滤规则动态显示：

| 北京时间段 | 市场状态 | 展示的市场列表 | 数据取值逻辑 |
| :--- | :--- | :--- | :--- |
| **00:00 ~ 09:30** | A股盘前 / 美股盘后 | `CN`, `HK`, `US`, `FUND` | A股取前一交易日数据，美股取今日清算隔夜数据 |
| **09:30 ~ 21:30** | A股/港股交易时段 | `CN`, `HK` (动态) | 美股未开盘（隔夜），基金未结算，故只展示交易中市场 |
| **21:30 ~ 24:00** | 美股交易时段 | `CN`, `HK`, `US`, `FUND` | 美股今日实时盘，A股/港股今日收盘，基金今日净值已出 |
| **非交易日 (周末/节假日)** | 闭市阶段 | `CN`, `HK`, `US`, `FUND` | 全部展示上一个交易日结算后的完整静态数据 |

### 休市守门（2026-10 新增，必须遵守）

上表只是「时段」规则；在此之上还有一层**休市守门**，两者叠加后才决定最终展示与合计：

1. **展示守门**（`_market_has_session`）：某市场**当天是交易日**，**或它最近一个交易日就是昨天**，才展示该市场。
   两者都不满足 → 判定休市中，**整段不展示**。
2. **合计守门**（`build_output_data` → `stale_markets`）：某市场的**取数日 != 报告主日期**时，
   该市场明细仍展示，但状态改写为 `（数据截至 YYYY-MM-DD·休市中，未计入当日盈亏）`，
   且**不计入 `summary.total_pnl_cny`**。

**为什么必须有这层**：长假期间 A股/基金连续多日没有新交易日，行情接口返回的是放假前那一天的
静态快照（腾讯行情时间戳仍是放假当天）。若不加守门，07:00 的盘前 cron 会把**同一个交易日的旧行情
当成「今日盈亏」天天重放并汇总**——2026 国庆就出现过 10-01~10-07 每天重复上报 09-30 的 A股涨跌，
把「全市场今日盈亏」污染成悬浮数字（例如节假日期间把前一日的 A股大额涨跌重复计入当日盈亏）。

**因此 cron/自动化禁止使用 `--force-market`**：该参数会绕过展示守门，把休市市场强行塞回来。

---

## 调用示例

### 方式一：默认调用（展示当前时间段的有效持仓明细）
```bash
uv run python skills/stock-portfolio-ledger/scripts/ledger.py --portfolio ~/.local/share/agent-skills/invest/portfolio.json
```

### 方式二：强行查看全市场持仓（无论是否在交易时间内）
```bash
uv run python skills/stock-portfolio-ledger/scripts/ledger.py --portfolio ~/.local/share/agent-skills/invest/portfolio.json --force-market CN,HK,US,FUND
```

### 方式三：以 JSON 格式输出并手动设定今日汇率（API 超时时适用）
```bash
uv run python skills/stock-portfolio-ledger/scripts/ledger.py --portfolio ~/.local/share/agent-skills/invest/portfolio.json --json --usd-cny 7.245 --hkd-cny 0.925
```

### 方式四：重算历史归档对账单（休市守门口径修正后使用）
```bash
# 重算指定日期（覆盖 history/ 下同名 .json/.md，原地修正合计与市场段）
uv run python skills/stock-portfolio-ledger/scripts/recompute_archive.py 2026-10-01 2026-10-02 2026-10-05

# 只预览不落盘；批量重算某日期之后的所有归档
uv run python skills/stock-portfolio-ledger/scripts/recompute_archive.py --dry-run --since 2026-10-01
```

脚本按 `stale_markets` 口径把休市市场从报告剔除、只用剩余市场重算 `total_pnl_cny`，
被剔除的数据原样保留在 `summary.excluded_markets`；**幂等**，已重算过的文件不会再次变化。
重算后如需覆盖 Drive 副本：`gog drive delete <fileId>` 再 `gog upload`（gog 无就地覆盖）。

---

## 示例输出

本技能的典型输出格式可参考以下真实快照：

- [A股交易时段示例](scripts/fixtures/ledger-snapshots/a-share-session-2026-04-03.json)
- [盘前时段示例](scripts/fixtures/ledger-snapshots/pre-market-cross-market-2026-04-07.json)
- [节假日示例](scripts/fixtures/ledger-snapshots/holiday-daytime-cross-market-2026-10-02.json)
- [纯股票持仓示例](scripts/fixtures/ledger-snapshots/real-stock-only-2026-04-01.json)

## Minimal Eval Suite

Use `references/minimal-eval-suite.md` as the regression source of truth for this skill.

Run the full minimal suite after changing `SKILL.md` or `scripts/ledger.py`:

```bash
uv run python skills/stock-portfolio-ledger/scripts/run_ledger_eval.py
```

Run a single case when debugging one path:

```bash
uv run python skills/stock-portfolio-ledger/scripts/run_ledger_eval.py --case unit-ledger
uv run python skills/stock-portfolio-ledger/scripts/run_ledger_eval.py --case snapshot-ledger
```

Use the preflight validator before real portfolio runs:

```bash
uv run python skills/stock-portfolio-ledger/scripts/validate_ledger.py \
  --portfolio ~/.local/share/agent-skills/invest/portfolio.json
```

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 5. 长假期间对账单把 A股/基金旧行情当成「今日盈亏」重复上报
> - **坑位表现**：国庆/春节等长假里，cron 每天 07:00 落进「盘前」分支，而该分支原先**无条件**返回
>   `CN/HK/US/FUND` 四个市场；A股与基金的取数日一直停在放假前最后一天（如 2026-09-30），
>   `today_pnl = (Current - PrevClose) × 持仓` 于是天天算出**同一个交易日的涨跌**并汇总进「全市场今日盈亏」。
> - **防范对策**：已内置**休市守门**（见上文「交易时间过滤与显示规则 → 休市守门」），无需手工干预。
>   **严禁**再用 `--force-market CN,HK,US,FUND` 强行覆盖——那正是当初把这个 bug 掩盖住的原因。
>   若看到某市场状态为 `（数据截至 …·休市中，未计入当日盈亏）`，说明守门生效，属正常。
>
> ### 6. A股日历不要照抄国务院「调休上班日」
> - **坑位表现**：把调休上班的周末（如 2026-01-04、02-14、02-28、09-20、10-10）当成 A股交易日，
>   会让长假后的 `prev_trading_day` 算错一天（2026-10-12 被算成 CN=2026-10-10）。
> - **防范对策**：交易所休市安排公告里的措辞是「**周末休市**」——即调休上班日 ≠ 交易日。
>   A股只按「周一至周五 且 不在节假日表」判定；每次拿到新年度公告先核对 `packages/invest_core/src/invest_core/trading_calendar/calendar.py`。

> [!WARNING]
> ### 1. 汇率来源与「静默偏差」（2026-10-11 重构为多源表决）
> - **历史坑**：取数失败时旧实现**静默**回退到硬编码 `7.23/0.91`（当日真实 6.69/0.85），
>   让所有美元/港元持仓的人民币金额虚高约 **8%**，而且没有任何告警——属于最贵的「静默错误」。
> - **现设计**（唯一的实现在 `packages/invest_core/src/invest_core/portfolio_ledger.py` 的 `get_exchange_rates`；
>   `scripts/ledger.py` 只 import，**不再保留副本**）：
>   优先级 = 手动指定 > 多源实时 > 本地缓存 > 静态兜底。
>
>   | 源 | 地址 | 口径 | 实测 |
>   |---|---|---|---|
>   | 新浪外汇 | `hq.sinajs.cn/list=fx_susdcny,fx_shkdcny`（需 Referer） | 即期·双币种 | 0.03s |
>   | 东方财富 | `push2his.eastmoney.com/api/qt/stock/kline/get?secid=133.USDCNH…` | 即期·仅美元 | 0.46s |
>   | Frankfurter | `api.frankfurter.dev/v1/latest?base=USD&symbols=CNY,HKD` | ECB 即期·双币种 | 1.05s |
>   | CFETS | `chinamoney.com.cn/r/cms/www/chinamoney/data/fx/ccpr.json` | **定盘中间价**·双币种 | 0.10s |
>
>   - **旧域名 `api.frankfurter.app` 已 301 停用**（参数 `from/to` → `base/symbols`），不要再改回去。
>   - **即期源之间做多数票表决**：离散度 > 1% 就打 `⚠️ 汇率多源分歧` 并按多数值入账——
>     专治「接口照常应答但内容已变」这类单点坏源。CFETS 是**中间价**，与即期差约 0.5%，
>     不参与表决，只在即期源全挂时兜底并打印口径提示。
>   - 取值区间守卫：美元/人民币须在 5~10、港元/人民币 0.6~1.3，超出即丢弃。
>   - 成功的取值写入 `~/.cache/hermes-stock-ledger/fx_last_good.json`；网络抖动时用它，
>     而不是回退到会过期的静态常量。
> - **防范对策**：看到任何 `⚠️` 就把当次账单视为「可能不准」，用 `--usd-cny/--hkd-cny` 显式指定重跑。
>   复核方式：`invest/history/ledger-*.json` 的 `summary.exchange_rates`。
>   **调整汇率来源请改 core**（改了 `scripts/ledger.py` 是无效的，那里已经没有实现了）。
>
> ### 2. 交易时段数据"不全"或"被截断"的困惑
> - **坑位表现**：用户在北京时间 14:00 询问"我想看一下我的总持仓对账单"，Agent 运行后只输出了 A股 和港股，用户困惑"美股和基金为什么不见了"。
> - **防范对策**：这是交易时间过滤规则的默认合理表现。但在非美股时段，如果用户希望强行查看包含美股在内的全市场对账，请**必须**在命令行中加上 `--force-market CN,HK,US,FUND` 强行覆盖过滤机制。
>
> ### 3. 路径使用问题导致 Agent 找不到底仓文件
> - **坑位表现**：Agent 接收到指令后，常常会使用模糊的相对路径去传参（如 `--portfolio portfolio.json`），导致 Python 抛出 `FileNotFoundError` 闪退崩溃。
> - **防范对策**：Agent 执行此技能时，请传入明确的绝对路径（默认 `~/.local/share/agent-skills/invest/portfolio.json`，或通过环境变量 / `.env` 配置 `INVEST_DATA_DIR`），并建议通过 `uv run --project ~/projects/agent-skills python ...` 从任意工作目录调用。调用前可运行 `validate_ledger.py`。
>
> ### 4. invest_core 模块导入失败
> - **坑位表现**：未使用仓库的 `uv` 虚拟环境执行脚本时，`from invest_core.portfolio_ledger import ...` 会抛出 `ModuleNotFoundError`。
> - **防范对策**：统一使用 `uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/stock-portfolio-ledger/scripts/ledger.py ...` 执行，确保加载已安装 `invest-core` 的 workspace 环境。
