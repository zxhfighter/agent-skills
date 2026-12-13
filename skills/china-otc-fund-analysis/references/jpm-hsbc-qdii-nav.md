# 摩根（JPM AM）境外基金 取数 · 份额判定 · 汇丰 QDII 映射

适用：持仓里 `market == "FUND"` 但是**境外基金**（卢森堡 SICAV，ISIN 以 `LU` 开头），常见于「汇丰」等银行的代客境外理财（QDII）/ 香港渠道。
这类标的**不能用 6 位场外基金代码抓净值**，必须按 ISIN 取数。

## 1. 取数：JPM AM 官方 JSON 端点（无需凭证、无需 cookie）

产品页是 SPA，浏览器直读拿不到数字；直接打它的后端接口。已验证 2026-10，均 200 且匿名可读：

| 用途 | 端点 |
|---|---|
| 最新净值 / 规模 / 业绩 / 份额列表 | `https://am.jpmorgan.com/FundsMarketingHandler/product-data?cusip={ISIN}&country=tw&role=per&userLoggedIn=false&language=zh` |
| 全历史净值序列 | `https://am.jpmorgan.com/FundsMarketingHandler/historicalData?cusip={ISIN}&country=tw&role=per&userLoggedIn=false&language=zh` |
| 全历史净值 Excel | `https://am.jpmorgan.com/FundsMarketingHandler/excel?type=historicalNav&cusip={ISIN}&country=tw&role=per&locale=zh-TW&fromDate=YYYY-MM-DD&toDate=YYYY-MM-DD` |

请求头给一个普通 UA + `Accept: application/json` + `Referer: https://am.jpmorgan.com/tw/zh/asset-management/per/products/` 即可。

### 关键字段

- `fundData.shareClass.nav` → `{price, date, changePercentage, currencyCode}`：**最新净值**。
- `fundData.shareClass.fundShareclassPerformanceReturn[]` → `returnPeriodIndicator` 取 `1DY/1WK/1MT/3MT/6MT/1YR/2YR/3YR/5YR/10Y/INC`，值为小数（`0.1844` = +18.44%）。
- `fundData.aum.{value,date}`：基金整体规模；`fundData.fundInceptionDate`；`shareClass.shareclassLaunchPrice`。
- `historicalData.historicalNAVList[]` → `[{date, navPrice}]`，全历史（环球企业债 3882 点，可回溯到 2010）。

### 浏览器兜底路径（要肉眼核对图表时）

页面会先把中国大陆/美国 IP 当成地区跳转，弹「您似乎位於美國，您想前往美國網站嗎？」：
1. 点 **「不需要，留在台灣網站」**；
2. 紧接着弹**使用條款** → 点 **「接受」**；
3. 之后 `#/historical-price`、`#/performance` 才会渲染。
只做取数的话没必要走浏览器，curl 直连端点更稳。

## 2. ⚠️ 份额陷阱：同名基金不同份额，净值量级完全不同

**按基金名猜份额，净值必错。** 同一只基金的不同份额（累计/分派/每月派息/对冲/币种）净值可以差 4 倍以上。实测（2026-10-08）：

| 基金 | 份额 | ISIN | 净值 |
|---|---|---|---|
| 摩根环球企业债券 | A股(累计) USD | LU0408846375 | **20.05** |
| 摩根环球企业债券 | A股(每月派息) USD | LU0537373747 | **85.91** |
| 摩根美国价值 | A股(累计) USD | LU0210536511 | **48.87** |
| 摩根美国价值 | A股(分派) USD | LU0119066131 | **57.91** |

**判定法（唯一可靠）：** 拿持仓的 `成本价` 去比对各候选份额**近 12 个月净值区间**，命中的才是真正持有的份额；再叠加渠道交叉验证。
不要拿「跌了 78%」当真——债券基金不可能亏 78%，那一定是抓错了份额。

## 3. 汇丰（中国）代客境外理财 ↔ 卢森堡基金 映射

「汇丰」账户 + 摩根基金，几乎都是汇丰中国 **代客境外理财计划－开放式海外基金（QDII）**，汇丰侧用 `IPFDxxxx` 参考编号，卖的是**分派/每月派息**类，不是累计类。
产品说明书 PDF（含 ISIN、净值、12 个月高低、派息记录）：
`https://www.hsbc.com.cn/content/dam/hsbc/cn/docs/investment/qdii/{编号}.pdf`

| 汇丰参考编号 | 汇丰名称 | 份额类别 | ISIN |
|---|---|---|---|
| IPFD2302 / IPFD3302 | 摩根环球企业债券基金 - 美元 - 分派 | A（每月派息）美元 | LU0537373747 |
| IPFD2327 | 摩根环球企业债券基金 - 人民币对冲 - 分派 | A（每月派息）人民币对冲 | LU2556245632 |
| IPFD2303 / IPFD3303 | 摩根环球企业债券基金 - 欧元对冲 - 分派 | A（每季派息）欧元对冲 | LU0748140935 |
| IPFD2061 / IPFD3061 | 摩根美国价值基金 - 美元 - 分派 | A（分派）美元 | LU0119066131 |
| IPFD2508 | 摩根美国价值基金 - 人民币对冲 - 累计 | A（累计）人民币对冲 | LU2499265663 |

注意：汇丰卖**摩根美国价值**只提供「美元-分派」和「人民币对冲-累计」两条，**没有美元累计类**；若账户确在汇丰且持有美元份额，就是分派类。

## 4. 口径：派息/每月派息份额的价格回报 ≠ 总回报

`nav.price` 是**价格回报**，不含已经分派出去的现金。
每月派息美元类年化派息率约 4.7%（每单位 ~0.35 美元/月，除息日净值同步下滑）。
所以：
- 用「现价 − 成本价」算累计盈亏，会**系统性低估**派息类份额的真实回报；
- 正确做法二选一：①把已收派息计入 `realized_pnl`；②改用该基金的**累计口径**（累计份额净值 / 累计净值曲线）比较。
- 写 `nav_override` 时必须钉**你实际持有那个份额**的净值（每月派息 ≠ 累计）。

## 5. 反例：6 位代码在境外基金上是陷阱

老写法用 `968001` / `968012` 这类 6 位码去东财抓净值，会抓到**完全不同的基金**：
东财 `968001` = 摩根亚洲总收益债券人民币对冲派息（6.61）；`968012` = 中银香港高息债（5.58）。
与持仓名、成本价全对不上，会凭空制造巨额假亏损。
968xxx 是**内地香港互认基金**代码，与汇丰中国 QDII 代销的海外基金无关。
遇到境外基金：**认 ISIN，不认 6 位码**；必要时用 `nav_override` 兜底。

## 6. 实测校准：JPM 接口 vs 汇丰 App（口径差异总结）

对比同一境外基金持仓在 JPM 公开接口与银行 App 中的估值口径，核心结论四条：

1. **估值日存在 T+1 偏差**：银行侧估值日通常比 JPM 台湾接口当日可见最新净值领先 1 个交易日，接口值与银行账单间约有 **0.1%–0.7%** 的正常时滞差，并非取数错误；需严格对齐银行账单时以银行侧净值为准。
2. **派息/每月派息份额：`现价 − 成本` 与总收益口径差异显著**：派息类份额的净值仅反映价格回报，不含历史现金分红；若不将累计现金分红计入 `realized_pnl`，往往会出现 10 个百分点以上的口径偏差（甚至将正收益持仓误判为浮亏）。
3. **用成本价反查份额**：用银行 App 的 `参考市值 ÷ 持仓数量` 反推净值、`(参考市值 − 未实现损益) ÷ 数量` 反推成本价，并与账本 `成本价` 比对即可准确锁定份额类别。
4. **反推银行账单汇率**：用银行 App 的「人民币合计 ÷ 美元市值合计」即可交叉验证银行侧折算汇率口径。

