---
name: china-otc-fund-analysis
description: "Use when analyzing China OTC funds (场外基金) — 清盘风险筛查与取数。"
version: 1.0.0
author: Hermes Agent (curator)
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [fund, 基金, 清盘, liquidation, investment, portfolio, china]
disable-model-invocation: true
---

# 场外基金分析（取数 · 清盘风险筛查 · 清盘后处理）

## When to Use

- 用户问「这只基金规模多大 / 会不会清盘 / 清盘了怎么办 / 帮我做基金体检」
- 用户拿一条基金清盘新闻问「我会不会中招」
- 要定期给持仓里的场外基金做风险排查
- 需要给 `market == "FUND"` 的持仓取规模 / 净值 / 基金公司等数据

不适用：个股、场内 ETF 行情、K 线图表 → 走 `stock-realtime-quote` / `stock-historical-kline` / `stock-kline-echarts`。

## 范围界定（先分类，再动手）

| 类型 | 识别 | 走哪条路 |
|---|---|---|
| **场外基金** | 持仓 `market == "FUND"`（代码 00xxxx / 01xxxx / 02xxxx） | 本技能 |
| **场内 ETF** | `market == "CN"` 且 159xxx / 588xxx | 行情接口。清盘前会先公告「终止上市」，**摘牌前可直接二级市场卖出**，比场外多一条退路 |
| **香港互认基金** | 968xxx（内地互认代码，东财有数） | 适用 SFC 规则，**不套内地阈值**，只提示用户问客户经理。⚠️ 968xxx 与汇丰中国 QDII 代销的海外基金**不是一回事**，别混用 |
| **境外基金（汇丰 QDII 等）** | ISIN 以 `LU` 开头的卢森堡 SICAV，账户标「汇丰」，汇丰侧编号 `IPFDxxxx` | 走 `references/jpm-hsbc-qdii-nav.md`：JPM AM 官方端点取数 + 按成本价反查份额 |

## 工作流

### 1. 涉及用户持仓 → 先同步

```bash
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/stock-portfolio-ledger/scripts/sync_portfolio_from_gist.py
```

Gist 是持仓唯一真实来源（详见 `stock-portfolio-ledger` 技能）；同步后筛 `market == "FUND"`。

### 2. 取数（Eastmoney 公开接口，无需凭证，带 `Referer: https://fund.eastmoney.com/`）

| 用途 | 端点 |
|---|---|
| 规模 / 成立日 / 类型 / 公司 | `https://fundmobapi.eastmoney.com/FundMNewApi/FundMNNBasicInformation?FCODE={code}&deviceid=1&plat=Android&product=EFund&version=6.2.8` |
| 批量最新净值 | `https://fundmobapi.eastmoney.com/FundMNewApi/FundMNFInfo?Fcodes={c1},{c2}&pageIndex=1&pageSize=50&plat=Android&appType=ttjj&product=EFund&Version=1&deviceid=1` |
| 基金全称 / 份额规模 | `https://fundf10.eastmoney.com/jbgk_{code}.html`（正则去标签后取字段） |

字段：`ENDNAV` 资产规模(元)、`FEGMRQ` 规模截止日、`ESTABDATE` 成立日、`FTYPE` 类型、`JJGS` 基金公司；净值端点给 `NAV` / `PDATE` / `NAVCHGRT`（日涨跌幅%）。**批量净值一次拿全组合，不要逐只循环。**

### 3. 一键筛查

```bash
# 全组合（读 $INVEST_DATA_DIR/portfolio.json 的 market==FUND 条目）+ 批量净值算市值盈亏
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/china-otc-fund-analysis/scripts/fund_screen.py --portfolio --nav
# 指定代码
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/china-otc-fund-analysis/scripts/fund_screen.py --codes 110011,005827,161725
```

若本仓库检出在其他路径，将上述 `~/projects/agent-skills` 替换为实际检出目录即可（支持在任意工作目录运行）。

### 4. 输出

表：`代码 | 名称 | 规模(亿) | 成立日 | 市值 | 累计盈亏 | 风险等级`，**表头必须标注规模截止日**；结尾提示下一季报披露后复核，并按「主动赎回 vs 被动清算」给出动作建议。

## 境外基金（卢森堡 SICAV / 汇丰 QDII）专门流程

`market == "FUND"` 但代码不是 6 位数字、或账户是「汇丰」+ 基金名带「摩根」时，走这条：

1. **先认 ISIN，不认 6 位码**。按 ISIN 打 JPM AM 后端端点（免凭证）：
   `https://am.jpmorgan.com/FundsMarketingHandler/product-data?cusip={ISIN}&country=tw&role=per&userLoggedIn=false&language=zh`
   （历史序列用 `historicalData`，同名参数；详见 `references/jpm-hsbc-qdii-nav.md`）
2. **反查份额**：拿持仓 `成本价` 比对同一基金各份额的近 12 个月净值区间，命中的才是实际持有份额。
   同名基金「累计 vs 分派/每月派息」净值量级能差 4 倍以上，按名字猜必错。
   债券基金报出 −70% 级浮亏时，先怀疑抓错份额，不要当成真实亏损上报。
3. **渠道交叉验证**：汇丰侧产品说明书 PDF（`https://www.hsbc.com.cn/content/dam/hsbc/cn/docs/investment/qdii/{IPFD编号}.pdf`）含 ISIN、净值、12 个月高低与派息记录，可直接确认份额类别。
4. **写 nav_override**：钉的是**实际持有份额**的最新净值（美元份额同时给 `currency` + `nav_override`）。
5. **派息类口径**：派息/每月派息份额的净值是价格回报，不含已分派现金；算累计盈亏时需把已收派息计入 `realized_pnl`，或改用累计份额口径。

## 铁律（每条都会把结论带偏）

1. **规模一律带截止日**。`ENDNAV` 截止上季末，天然滞后一个季度；不带截止日会把已经缩水一半的基金说成安全。不确定就写「暂无最新数据」，不要给光秃秃的数字。
2. **判定「发起式」必须读 `基金全称`，不能只看 `SHORTNAME`**。基金改名后简称常丢掉「发起」二字，只看简称会**漏掉全组合里风险最高的那只**（它是唯一有确定清盘日期的）。
3. **不要用 `web_search` 猜规模**。搜索结果里的「XX亿」多是旧闻或同类基金的数字，直接从接口取。
4. **`ENDNAV` 是基金整体规模，不是 A/C 份额类别的规模**。同一基金各类别共用该口径，不要按类别重复计风险。
5. **清盘是中性事件**，按清算净值返还，不是「钱打水漂」；真正的伤害是**把浮亏钉死成实亏** + 清算费 + 数月资金冻结。别写成「血本无归」，也别写成「没事」。
6. **行情接口对 6 位场外基金代码无效**。`hq.sinajs.cn` / eastmoney push2 只服务场内代码，拿它查 01xxxx/02xxxx/00xxxx 只会得到空值。
7. **境外基金（LU 开头 ISIN）一律不用 6 位码抓净值**。968xxx 是内地互认基金代码，拿它查汇丰代销的卢森堡基金只会抓到**另一只基金**（例如把 968001 抓成「摩根亚洲总收益债券」、968012 抓成「中银香港高息债」，导致净值量级完全错位并产生巨额假亏损）。
8. **同名基金不同份额净值量级不同**，必须用「成本价 ∈ 该份额近 12 个月净值区间」来判定份额，不能按名字猜（环球企业债累计 20.05 vs 每月派息 85.91）。

## 表述纪律

- **结论先行**：先用一句话回答「会不会清盘 / 清了怎么办」，再给数据与流程。
- 结尾按 `adversarial-investment-review` 模式给尖锐风控质询（止损位 / 触发条件 / 持仓周期 / 仓位占比）——用户认可这种模式。
- 若结论要发到 Telegram，改用分组精简格式，不要表格堆砌（见 `portfolio-statement-chat-delivery`）。
- 必附免责声明。

## 支持文件

- `references/liquidation-mechanics.md` — 清盘触发条件、清算流程时间线、主动赎回 vs 被动清算对比表、风险分级阈值。
- `scripts/fund_screen.py` — 一键筛查（基本信息 + 基金全称 + 批量净值 + 风险分级）。
