# agent-skills

**English** | [简体中文](./README.zh-CN.md)

A personal cross-agent skills repository compatible with **Antigravity**, **Claude Code**, **Codex**, and **Cursor**, following the flat [Agent Skills (`agentskills.io`)](https://agentskills.io) layout and [Agent Plugin](https://agent-plugins.org) manifest specification.

---

## Quick Start

### 1. Initialize the Python Virtual Environment (`uv`)

```bash
cd ~/projects/agent-skills
uv sync --extra all
```

`packages/invest_core` is installed automatically in editable mode as a `uv` workspace member, so every investment skill can import directly from `invest_core`.

### 2. Configure External Personal Data Paths

Personal portfolio holdings and ledgers are kept strictly outside this Git repository, defaulting to `~/.local/share/agent-skills/invest`. `invest_core` resolves configuration from any working directory in the following precedence order:

**Explicit CLI flags > Process environment variables (`INVEST_DATA_DIR`, `INVEST_*`, `PORTFOLIO_GIST_*`) > Repo-root `.env` > Defaults**

```bash
cp .env.example .env
# Edit .env to configure INVEST_DATA_DIR, optional PORTFOLIO_GIST_ID, and third-party API keys
```

### 3. Run Scripts From Any Working Directory

Use a full local checkout as the shared runtime and invoke scripts from any directory via `uv run --project` (replace `~/projects/agent-skills` with your checkout path):

```bash
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/<skill-name>/scripts/<script>.py
```

### 4. Connect to Agent Clients

- **Standard `skills` CLI (interactive selection)**:
  ```bash
  npx skills add ~/projects/agent-skills
  ```
- **Antigravity plugin mode**:
  ```bash
  agy plugin install ~/projects/agent-skills
  ```
- **Declarative local symlink sync** (protects conflicting third-party symlinks by default; prunes stale or legacy `ali-openclaw` links):
  ```bash
  uv run python scripts/sync_links.py --target gemini --dry-run
  uv run python scripts/sync_links.py --target gemini
  # Supports --target gemini|claude|codex|cursor|all; pass --force only to replace conflicting third-party symlinks
  ```

#### Cross-Host Quick Reference

| Client | Recommended Install Entry | Scope | Explicit Invocation | Explicit-Only Policy Source |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `sync_links.py --target gemini` or `agy plugin install ~/projects/agent-skills` | `~/.gemini/config/skills` or plugin | `/<skill-name>` or `/zxh-skills:<skill-name>` | `SKILL.md` (`disable-model-invocation: true`) |
| **Claude Code** | `sync_links.py --target claude` or `npx skills add` | `~/.claude/skills` | `/<skill-name>` | `SKILL.md` (`disable-model-invocation: true`) |
| **Codex** | `sync_links.py --target codex` | `~/.codex/skills` | `$<skill-name>` | `skills/<name>/agents/openai.yaml` (`allow_implicit_invocation: false`) |
| **Cursor** | `.cursor-plugin/plugin.json` or `sync_links.py --target cursor` | Plugin / `~/.cursor/skills` | `/<skill-name>` | `SKILL.md` (`disable-model-invocation: true`) |

For Antigravity-specific harness conventions, see [docs/harness/antigravity.md](./docs/harness/antigravity.md). Pre-migration architecture notes for the legacy 178-skill repository are archived in [docs/skills-architecture-report/](./docs/skills-architecture-report/00-总览与Agent无缝接入指南.md).

---

## Skills Catalog (29 Total)

To keep agent startup context lean, **8 high-frequency query skills** are enabled for automatic model invocation, while the remaining **21 heavy analysis / specialized utility skills** set `disable-model-invocation: true` in `SKILL.md` frontmatter (and mirror `allow_implicit_invocation: false` to `agents/openai.yaml` via `scripts/sync_codex_policy.py`) for explicit invocation on demand.

### 1. Quantitative Investing & Market Analysis (16 Skills + Shared `packages/invest_core`)

| Skill | Trigger | Responsibility | Dependencies |
| :--- | :---: | :--- | :--- |
| `stock-realtime-quote` | Auto | Real-time quotes for A-shares, HK stocks, US stocks, and funds | `invest_core` |
| `stock-historical-kline` | Auto | Daily/weekly/monthly historical K-line fetching with local cache | `invest_core` |
| `stock-indicators-lake` | Auto | Unified wide table across 9 technical indicator families | `invest_core` |
| `stock-market-sentiment` | Auto | Major index monitor for A-shares, HK, and US markets | `invest_core` |
| `stock-realtime-map` | Auto | Real-time industry sector heatmap (Eastmoney) | `invest_core` |
| `stock-portfolio-ledger` | Auto | Cross-market portfolio reconciliation, P&L accounting, and optional Gist sync | `invest_core` + `INVEST_DATA_DIR` |
| `stock-daily-review` | Explicit | Multi-dimensional post-market daily review report | `invest_core` + `stock-portfolio-ledger` |
| `stock-deep-dive-report` | Explicit | Institutional-style single-stock deep-dive HTML report generator | `invest_core` + `stock-indicators-lake` |
| `stock-health-check` | Explicit | 9-indicator technical health check and scoring | `invest_core` |
| `stock-kline-echarts` | Explicit | Interactive ECharts K-line HTML chart renderer | `invest_core` |
| `stock-technical-strategy-engine` | Explicit | Rule-based buy/sell zones, divergence detection, and strategy review engine | `invest_core` |
| `stock-daytime-scanner` | Explicit | A-share intraday 5-minute K-line T+0 / Reverse-T signal scanner | `invest_core` |
| `stock-catalyst-analyzer` | Explicit | Stock news/announcement catalyst de-watering and impact rating | `invest_core` |
| `stock-tv-screener` | Explicit | TradingView multi-market quantitative stock screener | `tvscreener` |
| `diagnosing-stock-fundamentals` | Explicit | 5-dimension fundamental financial radar + CNINFO compliance screening | `invest_core` |
| `china-otc-fund-analysis` | Explicit | China OTC fund liquidation risk screening and NAV/AUM lookup | `INVEST_DATA_DIR` |

### 2. Web Extraction, Media Processing & Utilities (13 Skills)

| Skill | Trigger | Responsibility | Runtime |
| :--- | :---: | :--- | :--- |
| `web-to-markdown` | Auto | Domain-routed URL-to-Markdown (`r.jina.ai` / `cuimp` TLS impersonation / Stealth for WeChat, Zhihu, Feishu) | Node.js (`npm install` on demand) |
| `youtube-transcript` | Auto | Multi-language YouTube subtitle & transcript fetcher (with RapidAPI fallback) | Python (`uv`) |
| `volc-tts` | Explicit | Volcengine TTS speech synthesis | Python (`uv`) |
| `edge-tts` | Explicit | Microsoft Edge TTS Chinese podcast & article narration | Python (`uv`) |
| `paddleocr-doc-parsing` | Explicit | PaddleOCR API layout parsing for scans/PDFs to Markdown | Python (`uv`) |
| `telegram-chat-exporter` | Explicit | Telethon group chat export and research signal extraction | Python (`uv`) |
| `svg-painter` | Explicit | Native inline SVG conceptual/architecture illustrations for Obsidian | Python (`uv`) |
| `svg-to-image` | Explicit | Batch local SVG rasterization to PNG/JPG (CairoSVG) | Python (`uv`) |
| `cdp-video-verification` | Explicit | CDP screen recording + top HUD captions + TTS narrated verification videos | Python + `ffmpeg` |
| `extract-x-video-urls` | Explicit | Extract native MP4/HLS video URLs from X/Twitter posts and articles | Python (stdlib) |
| `douyin-video-download` | Explicit | Download single Douyin videos as local no-watermark MP4s (SnapAny + direct CDN / `yt-dlp` fallback) | Python (stdlib) |
| `seedhub` | Explicit | SeedHub cloud-drive & magnet link lookup | Python (`uv`) |
| `pinme-deploy` | Explicit | One-command static site deployment to PinMe / IPFS | Node / CLI |

---

## Maintenance Commands

```bash
# 1. Sync Codex explicit-only policies (skills/*/agents/openai.yaml)
uv run python scripts/sync_codex_policy.py

# 2. Validate repository health (YAML frontmatter, clean boundaries, no leaked paths, policy sync)
uv run python scripts/validate_skills.py

# 3. Run offline unit tests
uv run pytest -m "not integration"
```

Unmodified third-party skill suites (such as `baoyu-skills`, `gstack`, `obsidian-skills`, `pstack`, `bruce-drawio`) are not vendored here; see [scripts/install_external.sh](./scripts/install_external.sh) to install them from upstream on demand.
