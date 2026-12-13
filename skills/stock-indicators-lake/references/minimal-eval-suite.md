# stock-indicators-lake 最小评测集

这个评测集用于给 `stock-indicators-lake` 做最小回归验证，优先覆盖两类高价值场景：

1. `merge_indicators.py` 的单元测试
2. 运行前输入与依赖的 preflight 校验

## Case 1: merge_indicators 单元测试

```json
{
  "case_id": "unit-merge-indicators",
  "description": "merge_indicators 单元测试",
  "test_targets": [
    "test_merge_indicators.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - 通过 `core.indicator_pipeline` 拉取并合并全量指标
  - 日期排序与字段保留
  - `main()` 在 `api` 场景下不再多传无意义的 `df=None`

## 前置校验命令

在真实运行前，先做输入与依赖检查：

```bash
uv run python skills/stock-indicators-lake/scripts/validate_indicators_lake.py \
  --symbol 600519 \
  --source api \
  --period day \
  --limit 100
```

## 输出模式建议

- 默认模式：同时输出表格和 JSON，适合交互式查看
- `--json-only`：适合下游脚本、Agent 或回测流程直接消费
- `--table-only`：适合只看终端宽表快照的人工巡检

## 最小回归命令

运行完整回归：

```bash
uv run python skills/stock-indicators-lake/scripts/run_indicators_lake_eval.py
```

只跑单个 case：

```bash
uv run python skills/stock-indicators-lake/scripts/run_indicators_lake_eval.py --case unit-merge-indicators
```
