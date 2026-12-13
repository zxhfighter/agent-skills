# 第一版策略模板

## 目录

- `strategy-520-pullback`
- `double-bottom-breakout`
- `double-top-breakdown`
- `macd-bullish-divergence`
- `macd-bearish-divergence`
- `volume-breakout`
- `volume-stagnation`
- `low-volume-pullback`
- `platform-breakout`
- `low-volume-new-high`
- `hammer-reversal`
- `support-breakdown`
- `bullish-engulfing-reversal`

## `strategy-520-pullback`

- 适用场景：趋势股日线回踩后的低吸判断
- 触发条件：
  - `MA5 > MA20`
  - 最新收盘仍在 `MA20` 上方
  - 最新收盘回踩 `MA5` 附近
- 失效条件：
  - 跌破 `MA20`
  - `MA20` 拐头向下
- 默认动作：`buy`

## `double-bottom-breakout`

- 适用场景：底部结构确认
- 触发条件：
  - 最近两个局部低点接近
  - 最新收盘突破颈线
  - 最新量能显著高于基线
- 失效条件：
  - 价格重新跌回颈线下方
  - 第二低点明显破第一低点
- 默认动作：`buy`

## `double-top-breakdown`

- 适用场景：顶部结构确认
- 触发条件：
  - 最近两个局部高点接近
  - 最新收盘跌破颈线
  - 最新量能显著高于基线
- 失效条件：
  - 跌破后快速收回颈线上方
  - 第二高点强势放量新高
- 默认动作：`sell`

## `macd-bullish-divergence`

- 适用场景：下跌末端的动能衰竭观察
- 触发条件：
  - 价格创新低
  - `DIF` 未创新低
  - 最新一根开始止跌或反抽
- 失效条件：
  - 后续继续放量破前低
- 默认动作：`buy`

## `macd-bearish-divergence`

- 适用场景：上涨末端的动能衰竭观察
- 触发条件：
  - 价格创新高
  - `DIF` 未创新高
  - 最新一根开始回落
- 失效条件：
  - 后续继续放量创新高
- 默认动作：`sell`

## `volume-breakout`

- 适用场景：平台或前高突破确认
- 触发条件：
  - 最新收盘突破前高
  - 最新成交量显著高于近几日均量
- 失效条件：
  - 次日迅速跌回突破位下方
- 默认动作：`buy`

## `volume-stagnation`

- 适用场景：高位冲高乏力、疑似派发
- 触发条件：
  - 最新成交量显著放大
  - 价格推进有限
  - 留下明显上影
- 失效条件：
  - 后续继续放量上攻并有效站稳新高
- 默认动作：`sell`

## `low-volume-pullback`

- 适用场景：上升趋势中的良性回踩
- 触发条件：
  - 整体仍处于上升趋势
  - 最新为缩量回调
  - 低点未跌破 `MA20`
- 失效条件：
  - 回踩放量跌破 `MA20`
- 默认动作：`buy`

## `platform-breakout`

- 适用场景：箱体或平台整理后的趋势延续
- 触发条件：
  - 前 5 根左右 K 线维持窄幅震荡
  - 最新收盘突破平台上沿
  - 最新成交量高于平台均量
- 失效条件：
  - 突破后快速跌回平台内部
- 默认动作：`buy`

## `low-volume-new-high`

- 适用场景：强趋势中的缩量新高
- 触发条件：
  - 最新价格创阶段新高
  - 最新量能低于近几日均量
  - `Close > MA5 > MA20`
- 失效条件：
  - 创新高后放量长上影
  - 价格重新跌破 `MA5`
- 默认动作：`buy`

## `hammer-reversal`

- 适用场景：下跌末端的止跌 K 线
- 触发条件：
  - 前序价格存在下跌
  - 最新 K 线下影显著长于实体
  - 收盘回到当日区间偏上侧
- 失效条件：
  - 次日继续放量破锤头低点
- 默认动作：`buy`

## `support-breakdown`

- 适用场景：趋势转弱或防守位失守
- 触发条件：
  - 最新价格跌破近期支撑
  - 同时失守 `MA20`
  - 成交量放大
- 失效条件：
  - 价格快速收回支撑上方
- 默认动作：`sell`

## `bullish-engulfing-reversal`

- 适用场景：短线下跌后的反包止跌
- 触发条件：
  - 前一根为阴线
  - 最新阳线实体完全吞没前一根实体
  - 出现在下跌后段
- 失效条件：
  - 次日无法延续，重新跌回前一根阴线实体内部
- 默认动作：`buy`
