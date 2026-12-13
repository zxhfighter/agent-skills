# AGENTS.md — `agent-skills` 仓库工程规范

本仓库是个人跨 Agent（Antigravity / Claude Code / Codex / Cursor）纯技能仓库，遵循 `agentskills.io` 一级扁平规范与 `plugin.json` 标准。

## 目录结构

```text
agent-skills/
├── skills/<skill-name>/          # 29 个自研/定制技能（每个目录含 SKILL.md）
├── packages/invest_core/         # 投研共享 Python 包（uv workspace 成员）
├── scripts/                      # 仓库工程脚本（sync_codex_policy / validate_skills / sync_links）
├── docs/                         # 跨宿主适配说明与架构剖析文档
├── tests/                        # 根级测试
├── plugin.json                   # 标准 Agent Plugin 清单（Antigravity 兼容）
└── pyproject.toml                # 唯一 Python 依赖声明（uv 管理）
```

## 核心约束

1. **Python 依赖管理（uv）**
   - 禁止使用 `pip` 或在单个技能目录内创建嵌套 `.venv`、`pyproject.toml`。
   - 所有 Python 脚本通过 `uv run --project ~/projects/agent-skills python <script.py>` 执行，或在仓库根目录 `uv run python ...`。
   - 共享投研底座已封装为标准包 `invest_core`（直接 `from invest_core...` 导入，禁止使用 `sys.path.insert` 相对路径黑魔法）。
2. **个人私密数据外置**
   - 持仓与历史对账归档位于本仓库之外，默认目录 `~/.local/share/agent-skills/invest`（可通过环境变量 `INVEST_DATA_DIR` 覆盖）。
   - 严禁向本仓库提交 `.env`、`*.session`、`output/`、个人持仓快照或第三方 `node_modules/`。
3. **上下文预算控制**
   - 非高频自动触发的重型技能应在 `SKILL.md` frontmatter 中标记 `disable-model-invocation: true`。
   - 修改任意 `SKILL.md` 的触发标记后，必须运行 `uv run python scripts/sync_codex_policy.py` 同步 Codex 的 `agents/openai.yaml`。
4. **提交前校验**
   ```bash
   uv run python scripts/validate_skills.py
   uv run pytest -m "not integration"
   ```
