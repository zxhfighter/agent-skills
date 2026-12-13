---
name: stock-daytime-scanner
description: >
  Use when the user wants to monitor one or more A-share stocks during trading hours for intraday
  T+0 buy/sell timing signals, automate intraday watching for Reverse-T (先高卖后低买) opportunities,
  or run a single on-demand scan to get the current signal status of their holdings.
  Supports keywords: 盯盘, 做T, 自动扫描, 反T信号, T+0, 盘中提醒, 信号扫描, 技术指标, 5分钟K线.
  Do NOT use for: long-term fundamental analysis, daily/weekly K-line analysis, portfolio P&L
  calculation, US stocks or HK stocks intraday trading, or backtesting historical signals.
version: 1.0.0
author: investor-agent
metadata:
  tags: [t0, intraday, scanner, cci, macd, vwap, reversal, a-share]
  related_skills: [stock-health-check, stock-realtime-quote, stock-portfolio-ledger]
dependency:
  python:
    - requests>=2.28.0
  env_vars: []
  install_time: <10秒（无额外安装）
disable-model-invocation: true
---

# stock-daytime-scanner：盘中 T+0 信号自动扫描器

## 触发条件

**使用本技能，当用户：**
- 说「帮我盯盘」、「自动扫描做T信号」、「5分钟K线有信号吗」
- 说「扫描一下 XXX 的反T时机」、「今天有没有做T机会」
- 持仓中某只股票想做当日反T，需要知道当前买卖信号强弱

**不使用本技能，当用户：**
- 只问当前股价（用 `stock-realtime-quote`）
- 做日线/周线级别分析（用 `stock-health-check`）
- 问基本面、财报、研报（超出本技能范围）
- 市场已收盘且用户不需要复盘（无意义，数据不更新）

---

## 快速上手

### 单次扫描（最常用）

```bash
# 支持从任意工作目录运行（将 ~/projects/agent-skills 替换为实际仓库检出路径）
# 扫描单只股票
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/stock-daytime-scanner/scripts/scanner.py \
  --symbols 600519 --costs 1500.00

# 同时扫描多只持仓股
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/stock-daytime-scanner/scripts/scanner.py \
  --symbols 600519,300750,601318 \
  --costs 1500.00,200.00,45.00

# 非交易时段强制扫描（收盘后复盘用）
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/stock-daytime-scanner/scripts/scanner.py \
  --symbols 600519,300750,601318 --costs 1500.00,200.00,45.00 --force
```

### 循环盯盘模式

```bash
# 每 5 分钟扫描一次，持续 2 小时（建议盘中后台运行）
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/stock-daytime-scanner/scripts/scanner.py \
  --symbols 600519,300750,601318 \
  --costs 1500.00,200.00,45.00 \
  --interval 300 \
  --duration 120
```

### 从持仓文件读取

```bash
# 自动读取 portfolio.json 里所有 A 股持仓（默认路径可通过 INVEST_DATA_DIR 覆盖）
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/stock-daytime-scanner/scripts/scanner.py \
  --portfolio ~/.local/share/agent-skills/invest/portfolio.json \
  --market CN \
  --interval 300
```

---

## 输入输出契约（IO Contract）

### Input

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `--symbols` / `-s` | string | 与 `--portfolio` 二选一 | 股票代码，逗号分隔（如 `600519,300750`） |
| `--costs` / `-c` | string | 否 | 成本价，顺序与 `--symbols` 对应（如 `1500.00,200.00`） |
| `--portfolio` / `-p` | string | 与 `--symbols` 二选一 | portfolio.json 文件路径，自动读取持仓 |
| `--market` / `-m` | string | 否 | 市场类型：`CN`/`HK`/`AUTO`，默认 `CN` |
| `--interval` / `-i` | int | 否 | 循环间隔（秒），`0` 表示只扫一次，默认 `0` |
| `--duration` / `-d` | int | 否 | 最大扫描时长（分钟），默认 `60` |
| `--force` / `-f` | flag | 否 | 强制扫描，忽略非交易时段判断 |
| `--json-only` / `-j` | flag | 否 | 只输出机器可读 JSON |

### Output（每只股票）

```
┌─ {股票名} ({代码}) │ 现价: {price} {涨跌%} │ 成本: {cost} ({盈亏%})
│  VWAP: {vwap}  │  15分趋势: {上行/下行/震荡}  │  CCI(5m): {值}  │  MACD柱(5m): {值}
│  🟢 买入信号: {描述}
│  🔴 卖出信号: {描述}
│  🟡 关注低吸: {描述}
│  🟠 关注高抛: {描述}
│  💡 综合建议: {建议}（多空分: {buy}/{sell}）
└──────────────────────────────────────────────
```

**JSON 模式输出字段：**

```json
{
  "symbol": "600519",
  "name": "贵州茅台",
  "current": 1520.00,
  "prev_close": 1500.00,
  "vwap": 1512.50,
  "trend_15m": "📉 下行",
  "latest_cci": -87.76,
  "latest_macd_hist": 0.0047,
  "signals": [{"type": "...", "signal": "buy|sell|watch_buy|watch_sell", "desc": "..."}],
  "buy_score": 2,
  "sell_score": 2,
  "signal_count": 2
}
```

---

## 信号体系

信号按强度分两级：

| 信号类型 | 图标 | 权重 | 触发示例 |
|----------|------|------|----------|
| `buy`（强买） | 🟢 | +3 | CCI 超卖回穿、MACD 金叉、W底突破 |
| `sell`（强卖） | 🔴 | +3 | CCI 超买回穿、MACD 死叉、M头跌破 |
| `watch_buy`（观察低吸） | 🟡 | +2 | CCI 深度超卖（<-120）、绿柱萎缩、VWAP 偏低 |
| `watch_sell`（观察高抛） | 🟠 | +2 | CCI 深度超买（>120）、红柱萎缩、VWAP 偏高 |

**多信号共振原则：buy_score ≥ 4 才是强信号，单信号不操作。**

详细信号判断逻辑见：`references/signal-rules.md`

---

## 失败策略（On Failure）

| 情况 | 原因 | 处理 |
|------|------|------|
| 分钟K线返回空 | 新浪接口限流（456）或代码格式错误 | 脚本自动重试 3 次（指数退避），仍失败则跳过该股票并打印警告 |
| 实时报价获取失败 | 网络超时或新浪接口异常 | 跳过 VWAP 信号，其余指标照常计算 |
| 代码不识别 | 港股 / 可转债 / 指数 | 显示 `❌ {symbol}: 无法获取 5 分钟 K 线数据`，跳过，继续扫描其他股票 |
| 非交易时段 | 收盘后 / 节假日 | 打印提示，建议加 `--force` 进行收盘复盘 |
| portfolio.json 读取失败 | 路径错误或格式不合法 | 显示 `❌ 读取持仓文件失败: {原因}`，退出并提示用户检查文件 |

---

## Pitfalls（已知坑）

> **坑 1：新浪接口对创业板/科创板有 456 限流**
>
> 当连续快速请求多只股票时，`300xxx`（创业板）和 `688xxx`（科创板）更易触发 456 限流。
> **修复**：脚本已内置 3 次指数退避重试（1s/2s/4s）。如仍失败，手动等待 10 秒后重试，或减少单次扫描股票数量（≤5只）。

> **坑 2：VWAP 计算值不合理（如异常高）**
>
> 腾讯财经行情字段 `[39]` 是 52 周高点而非 VWAP，误用会导致 VWAP 信号全部失真。
> **已修复**：使用新浪 `hq.sinajs.cn` 接口，以 `成交额 / 成交量` 计算真实分时均价。

> **坑 3：收盘后扫描显示「暂无信号」但数据实际是当天末根 Bar**
>
> 收盘后 5 分钟 K 线不再更新，CCI/MACD 锁定在收盘状态。MACD 红柱/绿柱萎缩类信号在收盘时特别容易误触发。
> **处理原则**：收盘后的扫描仅用于复盘，不作为次日操作依据。

> **坑 4：MACD 绿柱萎缩信号不代表立即反弹**
>
> 绿柱萎缩是「空头力竭」的预警，但从萎缩到金叉可能还需 3-6 根 K 线（15-30 分钟）。
> **操作原则**：绿柱萎缩信号作为 `watch_buy`，等到 CCI 同步从超卖区回穿才确认入场。

> **坑 5：在午休时段（11:30-13:00）循环扫描会不断显示「非交易时段」**
>
> 脚本的交易时段判断只包含上午 09:30-11:30 和下午 13:00-15:00，午休不扫描。
> **已知行为**：这是正确的，午休期间数据不更新。午盘开始（13:00）后自动恢复扫描。

---

## 参考文档

- 信号判断规则详解：`references/signal-rules.md`
- 反T操作纪律与操盘模板：`references/reverse-t-playbook.md`
