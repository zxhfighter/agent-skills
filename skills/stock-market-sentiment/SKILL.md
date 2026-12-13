---
name: stock-market-sentiment
description: >
  Use when user asks about market sentiment, index performance, how the market is doing
  today, or needs to check major indices like Shanghai Composite, Hang Seng, Dow Jones,
  Nasdaq, S&P 500. Fetches real-time index data for A-shares, Hong Kong stocks, and US stocks.
version: 1.1.0
author: 猎风者
dependency:
  python:
    - pandas>=2.0.0
  system: []
  env_vars: []
  internal:
    - invest_core.data_fetcher.tencent_client
  api:
    - qt.gtimg.cn (腾讯财经 - 指数行情主源)
metadata:
  hermes:
    tags: [stock, market, sentiment, index, market-overview, trading]
    related_skills: [stock-realtime-quote, stock-daily-review]
  last_updated: 2026-05-26
---

# stock-market-sentiment 大盘实时行情获取技能

获取 A 股、港股、美股三大核心市场的实时指数行情。交易时间内返回实时价格，非交易时间返回最新收盘价。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
python3 -c "import pandas; print('✅ 环境就绪')"

# 2. 验证 core 核心模块是否存在
python3 -c "from invest_core.data_fetcher.tencent_client import *; print('✅ core 模块就绪')"

# 3. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **覆盖完整性** | 必须包含 A股、港股、美股三大市场的核心指数 |
| **数据时效性** | 交易时间内返回实时价格，非交易时间返回最新收盘价 |
| **格式正确** | 价格保留 2 位小数，涨跌幅保留 2 位小数 |
| **响应速度** | 响应时间应在 100ms 级 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| ModuleNotFoundError: invest_core.* | 1. 确认已执行 `uv sync --extra all`<br>2. 使用仓库 uv 环境运行 | 改用 `uv run --project ~/projects/agent-skills python ...` |
| 网络超时 | 检查网络连接 | 等待后重试 |
| 部分指数无数据 | 检查是否为非交易时段 | 非交易时段返回昨收价是正常行为 |

---

## 监控覆盖

| 市场 | 指数 | 说明 |
|------|------|------|
| **A 股** | 上证指数、深证成指、创业板指 | A股三大核心指数 |
| **港股** | 恒生指数、恒生国企、恒生科技 | 港股核心指数 |
| **美股** | 道琼斯、纳斯达克、标普 500 | 美股三大核心指数 |

---

## 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `--raw` | flag | 否 | false | 直接打印原始 DataFrame（无色彩加工，适合脚本二次处理） |
| `--json` | flag | 否 | false | 以 JSON 格式输出数据 |

---

## 调用示例

### 基本用法

```bash
# 获取带颜色美化的大盘快照
uv run python skills/stock-market-sentiment/scripts/fetch_market.py

# 获取 JSON 格式数据供自动化脚本使用
uv run python skills/stock-market-sentiment/scripts/fetch_market.py --json

# 获取原始 DataFrame（适合脚本处理）
uv run python skills/stock-market-sentiment/scripts/fetch_market.py --raw
```

---

## 数据说明

- **指数颜色**：红涨绿跌（符合 A 股用户习惯）
- **更新时间**：显示交易所数据的最新更新时刻
- **指数数据**：由腾讯财经实时接口驱动，响应极快（100ms 级）
- **非交易时段**：返回最新收盘价，非实时价

---

## 与其他技能的关系

| 技能 | 关系 | 说明 |
|------|------|------|
| `stock-realtime-quote` | 互补定位 | quote 管个股价格，sentiment 管大盘指数 |
| `stock-daily-review` | 上游调用 | 复盘时调用本技能获取指数行情和情绪数据 |

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. 非交易时段返回昨收价
> - **坑位表现**：在非交易时段查询时，用户可能误以为返回的是实时价格。
> - **防范对策**：输出中应明确标注数据为"昨收价"或"最新收盘价"。
>
> ### 2. 美股交易时段差异
> - **坑位表现**：美股在北京时间深夜交易，国内用户白天查询看到的是前一交易日收盘价。
> - **防范对策**：明确告知用户当前处于美股非交易时段。
>
> ### 3. A股涨跌颜色习惯
> - **坑位表现**：输出采用红涨绿跌，符合 A股习惯，但国际行情通常相反。
> - **防范对策**：在多市场数据混合输出时，应保持一致的配色逻辑。
>
> ### 4. 数据更新延迟
> - **坑位表现**：在交易时段快结束时，指数数据可能存在轻微延迟。
> - **防范对策**：这是 API 正常行为，非技能问题。
