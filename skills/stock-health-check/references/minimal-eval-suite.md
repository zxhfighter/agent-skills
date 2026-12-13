# stock-health-check 最小评测集

这个评测集用于给 `stock-health-check` 做最小回归验证，优先覆盖两类高价值场景：

1. `fetch_all.py` 的单元测试
2. 运行前的参数与依赖 preflight 校验

## Case 1: fetch_all 单元测试

```json
{
  "case_id": "unit-fetch-all",
  "description": "fetch_all 单元测试",
  "test_targets": [
    "test_fetch_all.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - 通过 `core.indicator_pipeline` 拉取指标数据
  - `Vol(万)`、`MA20`、`RSI6`、`SAR_Trend` 等关键列映射
  - 数据获取失败时返回 `None`

## 前置校验命令

在真实运行前，先做输入与依赖检查：

```bash
uv run python skills/stock-health-check/scripts/validate_health_check.py \
  --symbol 600519 \
  --market AUTO \
  --period day \
  --limit 5
```

## 输出模式建议

- 默认模式：同时输出表格和 JSON，适合交互式查看
- `--json-only`：适合下游脚本、Agent 或批量处理直接消费
- `--table-only`：适合只看终端表格和点评的人工巡检

## 最小回归命令

运行完整回归：

```bash
uv run python skills/stock-health-check/scripts/run_health_check_eval.py
```

只跑单个 case：

```bash
uv run python skills/stock-health-check/scripts/run_health_check_eval.py --case unit-fetch-all
```
