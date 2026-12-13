# Harness Notes: Antigravity

本仓库技能正文保持宿主中立，在 Google Antigravity（CLI / App / IDE）中接入时注意以下约定：

- **安装方式**：
  - 独立技能模式：`uv run python scripts/sync_links.py --target gemini`（软链至 `~/.gemini/config/skills/`，以 `/<skill-name>` 调用）。
  - 插件模式：`agy plugin install ~/projects/agent-skills`（以 `/zxh-skills:<skill-name>` 调用）。
- **Python 运行环境**：执行任何 Python 技能脚本时统一使用：
  ```bash
  uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/<skill>/scripts/<script>.py
  ```
- **个人投研数据路径**：默认读取 `~/.local/share/agent-skills/invest/portfolio.json`，可通过 `INVEST_DATA_DIR` 环境变量覆盖。
- **内置能力互补**：
  - 网页搜索直接使用 Antigravity 原生 `search_web`，不再维护本地 SearXNG 技能。
  - 飞书内部文档直接使用已安装的官方 `lark-doc` / `lark-wiki` 技能；外部公开飞书/微信/知乎网页使用 `web-to-markdown`。
  - 浏览器交互验收使用内置 `browser` subagent。
