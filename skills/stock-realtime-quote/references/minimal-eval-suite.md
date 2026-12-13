# stock-realtime-quote 最小评测集

这个评测集用于给 `stock-realtime-quote` 做最小回归验证，优先覆盖两类高价值场景：

1. `fetch_prices.py` 的核心请求组装与输出路径
2. 运行前输入与依赖的 preflight 校验

## Case 1: fetch_prices 单元测试

```json
{
  "case_id": "unit-fetch-prices",
  "description": "fetch_prices 单元测试",
  "test_targets": [
    "test_fetch_prices.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - `AUTO` 市场推断
  - 持仓标准化复用 `core.portfolio_ledger`
  - 默认表格 + `## JSON` 双通道输出
  - `--json-only` 下的标准 JSON 输出契约
  - `--table-only` 下仅输出终端表格
  - 缺失报价时返回错误行而不是整体崩溃

## 前置校验命令

在真实运行前，先做输入与依赖检查：

```bash
uv run python skills/stock-realtime-quote/scripts/validate_stock_realtime_quote.py \
  600519 AAPL --market AUTO
```

## 最小回归命令

运行完整回归：

```bash
uv run python skills/stock-realtime-quote/scripts/run_stock_realtime_quote_eval.py
```

只跑单个 case：

```bash
uv run python skills/stock-realtime-quote/scripts/run_stock_realtime_quote_eval.py --case unit-fetch-prices
```
