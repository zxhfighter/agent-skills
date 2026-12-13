# core tests fixtures

- `portfolio-integration.json` 是 `core/tests/*integration.py` 的固定持仓夹具
- integration 测试只能读取这里的 fixture，不要直接读取 `~/.local/share/agent-skills/invest/portfolio.json`
- 原因是 `invest/portfolio.json` 属于真实业务底仓，会随着交易和调仓变化，导致测试不稳定
- 如果需要新增或调整 integration 用例，请优先修改 fixture，保证：
  - A 股样本不少于 5 个
  - 美股样本不少于 3 个
  - 基金样本不少于 5 个
- 如果某个 integration 测试需要特殊输入，新增独立 fixture 文件，不要回退到依赖真实持仓文件
