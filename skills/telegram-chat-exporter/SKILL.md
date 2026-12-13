---
name: telegram-chat-exporter
description: >
  Use when user asks to export Telegram chat history, analyze investment signals from
  chat messages, extract trading signals, or generate investment briefings from group chats.
  Exports chat records and uses LLM to identify stocks, sentiment, and trading signals.
version: 2.1.0
author: 猎风者
dependency:
  python:
    - telethon
    - pandas>=2.0.0
    - python-dotenv
  system: []
  env_vars:
    - API_ID (必填 - Telegram 应用 ID)
    - API_HASH (必填 - Telegram 应用哈希)
    - OPENROUTER_API_KEY (可选 - 用于自动分析)
    - http_proxy/https_proxy/socks_proxy (可选 - 代理设置)
  internal: []
metadata:
  hermes:
    tags: [telegram, chat, export, investment, signal, analysis]
    related_skills: [stock-realtime-quote]
  last_updated: 2026-05-26
disable-model-invocation: true
---

# telegram-chat-exporter 群聊投资信号挖掘技能

导出 Telegram 群聊/频道聊天记录，通过 LLM 自动分析投资信号，包括：标的识别、多空情绪、买卖点提取、宏观事件驱动分析。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
python3 -c "import telethon; import pandas; print('✅ 环境就绪')"

# 2. 检查 .env 配置文件是否存在
ls -la skills/telegram-chat-exporter/.env

# 3. 如果 .env 不存在，复制示例文件并填写配置
cp skills/telegram-chat-exporter/.env.example skills/telegram-chat-exporter/.env
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **数据完整性** | 必须导出 JSON 和 CSV 两种格式，保留完整消息信息 |
| **消息质量** | 自动过滤纯表情、空消息、系统消息等噪音 |
| **信号提取** | LLM 分析必须识别出标的、多空情绪、买卖点 |
| **断点恢复** | 每段分析结果独立保存，支持断点续传 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| EOFError when reading a line | 首次登录需要交互式验证 | 在本地终端手动运行一次完成登录 |
| `gemini: command not found` | gemini CLI 未安装 | 安装：`curl -fsSL https://opencode.ai/install \| bash` |
| API 配额耗尽 | 检查 Gemini 免费配额是否用完 | 充值、换用 opencode CLI、或使用 `--prompt-only` 手动模式 |
| 代理不生效 | 检查环境变量是否设置 | 确保 `http_proxy/https_proxy/socks_proxy` 已设置 |
| 会话文件过期 | 检查 session 文件 | 重新运行登录流程 |

---

## 核心功能

- **完整导出** - 导出任意群聊/对话所有消息，支持断点续拉、按日期范围过滤
- **多格式输出** - 同时导出 JSON（保留完整信息）和 CSV（方便数据分析）
- **消息预过滤** - 自动过滤纯表情，空消息，系统消息等噪音，提高分析质量
- **投资信号分析** - 通过 LLM 自动提取投资标的、多空情绪、买卖点、宏观事件
- **自动 LLM 调用** - 通过 `gemini` 或 `opencode` CLI 自动完成分段分析 + 全局总结
- **基础统计** - 活跃用户榜、小时分布、高频词（辅助参考）

---

## 完整工作流

```
Telegram API (telethon)
    ↓
1. 导出 → JSON + CSV                    (export_chat.py)
    ↓
2. 预过滤 → 去除噪音消息                  (llm_analyze.py 内置)
    ↓
3. 分段 → 投资导向 Prompt → LLM 分析      (llm_analyze.py)
    ↓
4. 结构化提取 → JSON 信号                  (extract_signals.py)
    ↓
5. 渲染简报 → Markdown 投资简报            (generate_report.py)
```

---

## 参数说明

### export_chat.py — 导出聊天记录

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `--chat` | string | 否 | .env 中的 TARGET_CHAT | 目标聊天（@群组用户名 / 群组ID / 邀请链接） |
| `--limit` | int | 否 | 0 | 限制消息数量（0=不限） |
| `--date` | string | 否 | - | 导出指定日期/范围（格式见下方） |
| `--output-dir` | string | 否 | output | 输出目录 |

`--date` 支持格式：
- `2026-04-17` — 导出当天 00:00:00 到 23:59:59
- `2026-04-17 10:00:00` — 导出从该时刻开始的消息
- `2026-04-17,2026-04-18` — 导出日期范围内的消息

### llm_analyze.py — 投资信号分析

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `input` | string | 是 | - | 输入文件（.json 或 .csv） |
| `--output`, `-o` | string | 否 | - | 输出路径 |
| `--tool`, `-t` | string | 否 | api | LLM 调用方式 (`api`, `gemini`, `opencode`) |
| `--model`, `-m` | string | 否 | - | 指定模型 |
| `--chunk-size`, `-c` | int | 否 | 2000 | 每段消息数 |
| `--prompt-only`, `-p` | flag | 否 | false | 只生成 prompt，不调用 LLM |
| `--no-filter` | flag | 否 | false | 跳过消息预过滤 |

### extract_signals.py — 投资信号结构化提取

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `input` | string | 是 | - | 输入文件（LLM 分析报告 .md） |
| `--output`, `-o` | string | 否 | - | 输出 JSON 路径 |
| `--tool`, `-t` | string | 否 | gemini | LLM CLI 工具 |
| `--model`, `-m` | string | 否 | - | 指定模型 |
| `--rules-only` | flag | 否 | false | 只用规则提取，不调用 LLM |

### generate_report.py — 投资简报生成

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `input` | string | 是 | - | 输入文件（extract_signals 的 .json） |
| `--output`, `-o` | string | 否 | - | 输出 Markdown 路径 |

### analyze_chat.py — 基础统计（辅助）

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `input` | string | 是 | - | 输入文件（.json 或 .csv） |
| `--top-users`, `-u` | int | 否 | - | 显示 Top N 活跃用户 |
| `--top-words`, `-w` | int | 否 | - | 显示 Top N 高频词 |

### list_dialogs.py — 列出最近对话

无参数，直接运行即可。

---

## 调用示例

### 一键执行完整流水线

```bash
# 步骤 1: 导出
uv run python skills/telegram-chat-exporter/scripts/export_chat.py --date 2026-04-17 --limit 2000

# 步骤 2-3: LLM 分析
uv run python skills/telegram-chat-exporter/scripts/llm_analyze.py output/MyGroup_20260417_120000.json

# 步骤 4: 提取信号
uv run python skills/telegram-chat-exporter/scripts/extract_signals.py output/MyGroup_20260417_120000_investment_report.md

# 步骤 5: 生成简报
uv run python skills/telegram-chat-exporter/scripts/generate_report.py output/MyGroup_20260417_120000_signals.json
```

### 其他调用方式

```bash
# 导出指定日期当天的消息
uv run python skills/telegram-chat-exporter/scripts/export_chat.py --chat @my_group --date 2026-04-17 --limit 2000

# 使用 OpenRouter API 自动分析
uv run python skills/telegram-chat-exporter/scripts/llm_analyze.py output/MyGroup.json -m anthropic/claude-3.5-sonnet

# 只生成 prompt 文件（手动复制到大模型）
uv run python skills/telegram-chat-exporter/scripts/llm_analyze.py output/MyGroup.json --prompt-only

# 基础统计
uv run python skills/telegram-chat-exporter/scripts/analyze_chat.py output/MyGroup.json --top-users 10
```

---

## 输出文件说明

| 文件 | 说明 |
|------|------|
| `*_investment_report.md` | LLM 全局投资分析报告 |
| `*_segments_all.md` | 所有分段分析的汇总 |
| `*_segment_N.md` | 每段的独立分析结果（断点恢复用） |
| `*_signals.json` | 结构化投资信号（JSON） |
| `*_briefing.md` | 最终投资简报（Markdown，可直接阅读） |

---

## 配置说明

1. 复制 `.env.example` 为 `.env`
2. 编辑 `.env` 填入你的 Telegram `API_ID`, `API_HASH`
3. 若要使用自动分析，填入 `OPENROUTER_API_KEY`
4. 首次运行导出脚本时会提示登录 Telegram 账号

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. 首次运行需要交互式登录
> - **坑位表现**：`EOFError when reading a line` 因为 Telegram 首次登录需要输入手机号和验证码。
> - **防范对策**：在本地终端手动运行一次 `list_dialogs.py` 完成登录，生成 `telegram_session.session` 文件后即可在非交互式环境运行。
>
> ### 2. Gemini API 配额耗尽
> - **坑位表现**：自动分析一直超时，所有段都分析失败，报错 `You have exhausted your capacity on this model`。
> - **防范对策**：充值增加配额、换用 opencode CLI、或使用 `--prompt-only` 手动模式。
>
> ### 3. 代理设置不生效
> - **坑位表现**：连接超时，脚本无法访问 Telegram API。
> - **防范对策**：确保环境变量 `http_proxy/https_proxy/socks_proxy` 已设置。Hermes 作为 launchd 服务运行时不会继承 shell 环境变量，需要手动配置。
>
> ### 4. 会话文件过期
> - **坑位表现**：报会话认证错误。
> - **防范对策**：删除旧的 `.session` 文件，重新运行登录流程。
>
> ### 5. 消息量过大导致分析超时
> - **坑位表现**：大量消息一次性发送给 LLM 导致超时。
> - **防范对策**：使用 `--chunk-size` 分段处理，每段独立保存支持断点恢复。
