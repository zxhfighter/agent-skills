# agent-skills

[English](./README.md) | **简体中文**

个人跨 Agent 纯技能仓库（兼容 Antigravity、Claude Code、Codex、Cursor），遵循 [Agent Skills (`agentskills.io`)](https://agentskills.io) 一级扁平规范与 [Agent Plugin](https://agent-plugins.org) 清单标准。

---

## 快速安装与初始化

### 1. 初始化 Python 虚拟环境（`uv`）

```bash
cd ~/projects/agent-skills
uv sync --extra all
```

`packages/invest_core` 会作为 uv workspace 包自动以 editable 模式安装，所有投研技能可直接 `from invest_core import ...`。

### 2. 配置外部个人数据路径

个人持仓与账本数据与本代码仓解耦，默认位于 `~/.local/share/agent-skills/invest`。`invest_core` 按以下优先级解析配置（任意工作目录均生效）：

**CLI 显式参数 > 进程环境变量（`INVEST_DATA_DIR` / `INVEST_*` / `PORTFOLIO_GIST_*`） > 仓库根目录 `.env` > 默认路径**

```bash
cp .env.example .env
# 按需编辑 .env 中的 INVEST_DATA_DIR、可选 PORTFOLIO_GIST_ID 及第三方 API 密钥
```

### 3. 从任意工作目录执行脚本

推荐以完整本地 checkout 作为共享运行时，在任意目录均可通过 `--project` 调用（将 `~/projects/agent-skills` 替换为实际检出路径）：

```bash
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/<skill-name>/scripts/<script>.py
```

### 4. 接入到 Agent 客户端

- **标准 `skills` CLI（按需勾选）**：
  ```bash
  npx skills add ~/projects/agent-skills
  ```
- **Antigravity 插件模式**：
  ```bash
  agy plugin install ~/projects/agent-skills
  ```
- **本地声明式软链同步（保护第三方同名软链，自动清理失效/旧 `ali-openclaw` 软链）**：
  ```bash
  uv run python scripts/sync_links.py --target gemini --dry-run
  uv run python scripts/sync_links.py --target gemini
  # 支持 --target gemini|claude|codex|cursor|all；仅在显式传 --force 时接管第三方同名软链
  ```

#### 跨宿主接入速查

| 宿主客户端 | 推荐安装入口 | 作用域 | 显式调用方式 | 显式-only 策略来源 |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `sync_links.py --target gemini` 或 `agy plugin install ~/projects/agent-skills` | `~/.gemini/config/skills` 或插件 | `/<skill-name>` 或 `/zxh-skills:<skill-name>` | `SKILL.md` (`disable-model-invocation: true`) |
| **Claude Code** | `sync_links.py --target claude` 或 `npx skills add` | `~/.claude/skills` | `/<skill-name>` | `SKILL.md` (`disable-model-invocation: true`) |
| **Codex** | `sync_links.py --target codex` | `~/.codex/skills` | `$<skill-name>` | `skills/<name>/agents/openai.yaml` (`allow_implicit_invocation: false`) |
| **Cursor** | `.cursor-plugin/plugin.json` 或 `sync_links.py --target cursor` | 插件 / `~/.cursor/skills` | `/<skill-name>` | `SKILL.md` (`disable-model-invocation: true`) |

更多 Antigravity 宿主约定见 [docs/harness/antigravity.md](./docs/harness/antigravity.md)。历史迁移前的 178 技能剖析文档归档于 [docs/skills-architecture-report/](./docs/skills-architecture-report/00-总览与Agent无缝接入指南.md)。

---

## 技能总览（共 29 个）

为控制 Agent 启动上下文预算，**8 个高频查询类技能**默认自动触发，其余 **21 个重型分析/专项工具技能**在 frontmatter 标为 `disable-model-invocation: true`（同时通过 `scripts/sync_codex_policy.py` 同步生成 `agents/openai.yaml`），需要时显式调用即可。

### 1. 金融投研与量化分析（16 个 + 共享包 `packages/invest_core`）

| 技能 | 触发模式 | 职责 | 依赖关系 |
| :--- | :---: | :--- | :--- |
| `stock-realtime-quote` | 自动 | A/港/美股与基金实时报价 | `invest_core` |
| `stock-historical-kline` | 自动 | 日/周/月历史 K 线抓取与缓存 | `invest_core` |
| `stock-indicators-lake` | 自动 | 9 大技术指标统一宽表计算 | `invest_core` |
| `stock-market-sentiment` | 自动 | A/港/美主要指数盘面情绪 | `invest_core` |
| `stock-realtime-map` | 自动 | 东方财富实时行业板块热力图 | `invest_core` |
| `stock-portfolio-ledger` | 自动 | 跨市场持仓对账、盈亏核算与可选 Gist 同步 | `invest_core` + `INVEST_DATA_DIR` |
| `stock-daily-review` | 显式 | 盘后多维度综合复盘报告 | `invest_core` + `stock-portfolio-ledger` |
| `stock-deep-dive-report` | 显式 | 机构级个股深度研报 HTML 生成 | `invest_core` + `stock-indicators-lake` |
| `stock-health-check` | 显式 | 9 指标综合技术面体检与评分 | `invest_core` |
| `stock-kline-echarts` | 显式 | ECharts 交互式 K 线 HTML 图表 | `invest_core` |
| `stock-technical-strategy-engine` | 显式 | 规则化买卖区、背离与策略复盘引擎 | `invest_core` |
| `stock-daytime-scanner` | 显式 | A 股盘中 5 分钟 K 线 T+0/反 T 信号扫描 | `invest_core` |
| `stock-catalyst-analyzer` | 显式 | 个股新闻/公告催化剂去水与影响评级 | `invest_core` |
| `stock-tv-screener` | 显式 | TradingView 跨市场多字段量化选股 | `tvscreener` |
| `diagnosing-stock-fundamentals` | 显式 | 5 维财务基本面雷达 + 巨潮合规排雷 | `invest_core` |
| `china-otc-fund-analysis` | 显式 | 场外基金清盘风险筛查与取数 | `INVEST_DATA_DIR` |

### 2. 网页抽取、媒体处理与实用工具（13 个）

| 技能 | 触发模式 | 职责 | 运行时 |
| :--- | :---: | :--- | :--- |
| `web-to-markdown` | 自动 | 域名路由转 Markdown（Jina / `cuimp` TLS 伪装 / Stealth 覆盖微信·知乎·飞书） | Node.js (`npm install` 按需) |
| `youtube-transcript` | 自动 | YouTube 多语言字幕拉取（含 RapidAPI 降级） | Python (`uv`) |
| `volc-tts` | 显式 | 火山引擎 TTS 语音合成 | Python (`uv`) |
| `edge-tts` | 显式 | 微软 Edge TTS 中文播客/文章配音 | Python (`uv`) |
| `paddleocr-doc-parsing` | 显式 | PaddleOCR API 扫描件/PDF 版面解析转 Markdown | Python (`uv`) |
| `telegram-chat-exporter` | 显式 | Telethon 群聊导出与投研信号提取 | Python (`uv`) |
| `svg-painter` | 显式 | Obsidian 原生内联 SVG 概念/架构插画 | Python (`uv`) |
| `svg-to-image` | 显式 | 本地 SVG 批量栅格化转 PNG/JPG（CairoSVG） | Python (`uv`) |
| `cdp-video-verification` | 显式 | CDP 录屏 + 顶栏 HUD 字幕 + TTS 配音验收视频 | Python + `ffmpeg` |
| `extract-x-video-urls` | 显式 | 提取 X/Twitter 帖子与文章原视频 MP4/HLS 地址 | Python (stdlib) |
| `douyin-video-download` | 显式 | 抖音单视频无水印 MP4 下载（SnapAny 解析 + CDN 直下 / `yt-dlp` 降级） | Python (stdlib) |
| `seedhub` | 显式 | SeedHub 影视网盘/磁力链接抓取 | Python (`uv`) |
| `pinme-deploy` | 显式 | PinMe / IPFS 静态站点一键部署 | Node / CLI |

---

## 日常维护命令

```bash
# 1. 同步 Codex 显式调用策略（skills/*/agents/openai.yaml）
uv run python scripts/sync_codex_policy.py

# 2. 全量技能健康检查（frontmatter、无脏目录、无旧路径泄露、策略一致）
uv run python scripts/validate_skills.py

# 3. 运行离线单元测试
uv run pytest -m "not integration"
```

未修改的第三方外部套件（如 `baoyu-skills`、`gstack`、`obsidian-skills`、`pstack`、`bruce-drawio`）不再囤积于本仓库，按需查看 [scripts/install_external.sh](./scripts/install_external.sh) 从上游安装。
