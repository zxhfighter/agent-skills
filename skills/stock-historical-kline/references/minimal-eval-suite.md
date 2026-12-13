# stock-historical-kline 最小评测集

这个评测集用于给 `stock-historical-kline` 做最小回归验证，优先覆盖三类高价值场景：

1. `fetch_kline.py` 的核心参数透传与标准 JSON 输出契约
2. 运行前输入与依赖的 preflight 校验
3. 最小回归入口本身的 case 编排

## Case 1: fetch_kline 单元测试

```json
{
  "case_id": "unit-fetch-kline",
  "description": "fetch_kline 单元测试",
  "test_targets": [
    "test_fetch_kline.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - `symbol / market / period / fq / cache_ttl` 参数透传
  - 返回 `Date / Open / Close / High / Low / Volume` 六列
  - `--output json` 返回 `schema_version / meta / summary / records`
  - 错误路径保持 `{ "error": "..." }` 结构

## Case 2: validate_historical_kline 单元测试

```json
{
  "case_id": "unit-validate-historical-kline",
  "description": "validate_historical_kline 单元测试",
  "test_targets": [
    "test_validate_historical_kline.py"
  ]
}
```

- `类型`: 正例 + 反例
- `覆盖重点`:
  - `symbol / market / period / limit / output / cache_ttl` 参数校验
  - 依赖导入检查与 PASS/FAIL 报告结构

## Case 3: run_historical_kline_eval 单元测试

```json
{
  "case_id": "unit-run-historical-kline-eval",
  "description": "run_historical_kline_eval 单元测试",
  "test_targets": [
    "test_run_historical_kline_eval.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - 最小回归 case 清单不缺项
  - `uv run pytest` 命令拼装保持稳定

## 前置校验命令

在真实运行前，先做输入与依赖检查：

```bash
uv run python skills/stock-historical-kline/scripts/validate_historical_kline.py \
  --symbol 600519 --market AUTO --period day --limit 30 --output text
```

## 最小回归命令

运行完整回归：

```bash
uv run python skills/stock-historical-kline/scripts/run_historical_kline_eval.py
```

只跑单个 case：

```bash
uv run python skills/stock-historical-kline/scripts/run_historical_kline_eval.py --case unit-fetch-kline
```
