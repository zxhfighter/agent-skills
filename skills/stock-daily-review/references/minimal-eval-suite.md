# stock-daily-review 最小评测集

这个评测集用于给 `stock-daily-review` 做最小回归验证，优先覆盖三类高价值场景：

1. 默认持仓路径与持仓穿透逻辑
2. 技术面信号与评论生成
3. 主流程文本输出与降级状态摘要

## Case 1: daily_review 单元测试

```json
{
  "case_id": "unit-daily-review",
  "description": "daily_review 单元测试",
  "test_targets": [
    "test_daily_review.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - 默认持仓路径解析
  - `portfolio.json` / JSON 字符串两种输入来源
  - 技术面信号检测与一句话评论
  - 盘后复盘主流程输出和降级状态摘要

## 前置校验命令

在真实运行前，先做输入与依赖检查：

```bash
uv run python skills/stock-daily-review/scripts/validate_daily_review.py \
  --tech-top-n 5
```

## 最小回归命令

运行完整回归：

```bash
uv run python skills/stock-daily-review/scripts/run_daily_review_eval.py
```

只跑单个 case：

```bash
uv run python skills/stock-daily-review/scripts/run_daily_review_eval.py --case unit-daily-review
```

## 输出模式说明

- 默认模式：先输出终端复盘报告，再输出 `## JSON` 标记后的标准 JSON
- `--json-only`：只输出标准 JSON，适合下游脚本或 Agent
- `--terminal-only`：只输出终端复盘报告，适合人工查看
- 下游程序：优先使用 `--json-only`
