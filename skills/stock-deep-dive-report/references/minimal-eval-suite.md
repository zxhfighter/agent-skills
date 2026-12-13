# stock-deep-dive-report 最小评测集

这个评测集用于给 `stock-deep-dive-report` 做最小回归验证，优先覆盖两类高价值场景：

1. `generate_report.py` 的核心 HTML 生成逻辑
2. 运行前输入与依赖的 preflight 校验

## Case 1: generate_report 单元测试

```json
{
  "case_id": "unit-generate-report",
  "description": "generate_report 单元测试",
  "test_targets": [
    "test_generate_report.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - 通过 `core.data_utils.kline_loader` 加载 K 线数据
  - 模板占位符渲染
  - HTML 生成成功并写出目标文件
  - stdout 输出 `## JSON` 标记后的标准 JSON 元数据

## 前置校验命令

在真实运行前，先做输入与依赖检查：

```bash
uv run python skills/stock-deep-dive-report/scripts/validate_deep_dive_report.py \
  --config skills/stock-deep-dive-report/scripts/config_example.json
```

## 最小回归命令

运行完整回归：

```bash
uv run python skills/stock-deep-dive-report/scripts/run_deep_dive_report_eval.py
```

只跑单个 case：

```bash
uv run python skills/stock-deep-dive-report/scripts/run_deep_dive_report_eval.py --case unit-generate-report
```

## 输出模式说明

- 默认模式：生成 HTML 报告文件，并在 stdout 输出 `## JSON` 标记后的标准 JSON
- `--json-only`：只输出标准 JSON，适合下游脚本或 Agent
- `--html-only`：只输出 HTML 报告结果，适合人工触发或文件落盘场景
- 下游程序：优先使用 `--json-only`
