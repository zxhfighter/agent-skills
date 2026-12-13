# stock-portfolio-ledger 最小评测集

这个评测集用于给 `stock-portfolio-ledger` 做最小回归验证，优先覆盖两类高价值场景：

1. 核心账本逻辑单元测试
2. 跨时段快照回放测试

每次修改 `SKILL.md`、`ledger.py` 或交易时段规则后，至少回归这两组样本。

## Case 1: 账本核心单元测试

```json
{
  "case_id": "unit-ledger",
  "description": "账本核心单元测试",
  "test_targets": [
    "test_ledger.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - 盘前 / A股交易时段 / 美股交易时段 / 非交易日的市场展示逻辑
  - `build_stock_entry()` 的盈亏与评论规则
  - Markdown / JSON 输出结构
  - 强制市场覆盖和排序行为

## Case 2: 跨时段快照回放

```json
{
  "case_id": "snapshot-ledger",
  "description": "跨时段快照回放测试",
  "test_targets": [
    "test_ledger_snapshot.py"
  ]
}
```

- `类型`: 正例
- `覆盖重点`:
  - `a-share-session-2026-04-03.json`
  - `pre-market-cross-market-2026-04-07.json`
  - `holiday-daytime-cross-market-2026-10-02.json`
  - `real-stock-only-2026-04-01.json`
- `通过标准`:
  - 快照回放结果与预期输出一致
  - 汇率、跨市场日期、排序和评论不发生回归

## 最小回归命令

运行完整回归：

```bash
uv run python skills/stock-portfolio-ledger/scripts/run_ledger_eval.py
```

只跑单个 case：

```bash
uv run python skills/stock-portfolio-ledger/scripts/run_ledger_eval.py --case unit-ledger
uv run python skills/stock-portfolio-ledger/scripts/run_ledger_eval.py --case snapshot-ledger
```

## 前置校验命令

在实际调用账本脚本前，先做 preflight 检查：

```bash
uv run python skills/stock-portfolio-ledger/scripts/validate_ledger.py \
  --portfolio ~/.local/share/agent-skills/invest/portfolio.json
```
