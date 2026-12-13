# stock-kline-echarts 最小评测集

这个评测集用于给 `stock-kline-echarts` 做最小回归验证，优先覆盖两类高价值场景：

1. `render_kline.py` 的核心绘图路径
2. 运行前输入与依赖的 preflight 校验

## Case 1: render_kline 单元测试

```json
{
  "case_id": "unit-render-kline",
  "description": "render_kline 单元测试",
  "test_targets": [
    "test_render_kline.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - API 获取路径能调用 `core.kline_service`
  - HTML 文件实际生成成功
  - 结果中包含图表核心片段

## 前置校验命令

在真实运行前，先做输入与依赖检查：

```bash
uv run python skills/stock-kline-echarts/scripts/validate_stock_kline_echarts.py \
  --symbol 600519 --market AUTO --period day --limit 100 --output kline.html --source api
```

## 最小回归命令

运行完整回归：

```bash
uv run python skills/stock-kline-echarts/scripts/run_stock_kline_echarts_eval.py
```

只跑单个 case：

```bash
uv run python skills/stock-kline-echarts/scripts/run_stock_kline_echarts_eval.py --case unit-render-kline
```
