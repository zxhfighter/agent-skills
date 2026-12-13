# 07 - 知识库 (Obsidian) 与 IM 通道扩展类技能核心原理剖析

本分类共包含 **6 个技能**：4 个面向 Obsidian 知识库生态的语法/Schema/CLI/Canvas 技能，以及 2 个面向 OpenClaw `qqbot` 插件的定时推送与富媒体出站协议技能。

---

## 一、 分类架构图

```mermaid
flowchart LR
    subgraph Obsidian ["Obsidian 知识库生态 (4个)"]
        OMD["obsidian-markdown<br/>Wikilinks / Callouts / Frontmatter"]
        OBase["obsidian-bases<br/>.base YAML (filters/formulas/views)"]
        OCLI["obsidian-cli<br/>IPC 直连运行中的 Obsidian 桌面端"]
        OJson["json-canvas<br/>generate.py (prose->.canvas+Mermaid)<br/>validate.py (Spec 1.0 校验)"]
    end

    subgraph QQBot ["OpenClaw QQBot 通道扩展 (2个)"]
        QCron["qqbot-cron<br/>cron 工具 (isolated agentTurn + deliver=true)<br/>突破 1h message_id 过期限制"]
        QMedia["qqbot-media<br/>Agent 输出 &lt;qqimg&gt;...&lt;/qqimg&gt; 或 QQBOT_PAYLOAD<br/>-> extensions/qqbot/src/outbound.ts 拦截上传"]
    end
```

---

## 二、 Obsidian 知识库技能群（4 个）

| 技能名称 | 路径 | 核心底层原理 | 入口 / 脚本 / 依赖 |
| :--- | :--- | :--- | :--- |
| `obsidian-markdown` | `skills/obsidian-markdown` | 纯知识规范技能（含 `CALLOUTS.md` / `EMBEDS.md` / `PROPERTIES.md`）：定义 Obsidian 扩展 Markdown 语法——双链 `[[Note#Heading^block]]`、嵌入 `![[...]]`、提示框 `> [!type]`、YAML Properties、嵌套 `#tag`、`%%注释%%`、`==高亮==` 与 `internal-link` 类 Mermaid 图 | 无脚本，纯规范 |
| `obsidian-bases` | `skills/obsidian-bases` | 纯 Schema 规范技能（含 `FUNCTIONS_REFERENCE.md`）：定义 `.base` 数据库视图 YAML 结构，涵盖全局/视图级 `filters`（`and`/`or`/`not`）、计算列 `formulas`、`summaries`、`table`/`cards`/`list`/`map` 视图及 `Duration`/日期运算避坑规则 | 无脚本（`map` 视图运行时需 Obsidian Maps 社区插件） |
| `obsidian-cli` | `skills/obsidian-cli` | 命令行参考技能：通过官方 `obsidian` CLI 以 `key=value` 参数与布尔 Flag 通过 IPC 驱动**正在运行的** Obsidian 桌面端，支持笔记/日记/属性/任务/反链操作及插件热重载、JS `eval`、控制台/DOM/截图调试 | 依赖系统 `obsidian` CLI 与已打开的 Obsidian 桌面应用 |
| `json-canvas` | `skills/json-canvas` | 结合 JSON Canvas 1.0 规范与双 Python 标准库脚本：<br>1. `generate.py`：正则解析简短描述中的引号节点与 `->` 关系，生成 16 位 Hex ID（`secrets.token_hex(8)`），支持 `sequential`/`grid`/`tree` 布局并打印 Mermaid 预览；<br>2. `validate.py`：校验 `nodes`/`edges` 必填字段、整型坐标、全局 ID 唯一性与连线引用完整性 | `uv run python skills/json-canvas/scripts/generate.py -i "..." -l tree -o out.canvas`<br>`validate.py -i file.canvas`（纯标准库） |

---

## 三、 QQBot IM 通道扩展技能（2 个）

### 1. `extensions/qqbot/skills/qqbot-cron`（定时提醒与主动推送协议）
- **核心原理**：由于 QQ 机器人被动回复依赖的 `message_id` 仅 1 小时有效，定时提醒必须走主动消息通道。本技能规范 Agent 调用 OpenClaw 内置 `cron` 工具（`action: add | list | remove`）时，强制使用以下载荷结构：
  - `schedule.kind: "at"`（一次性绝对毫秒时间戳 `atMs`）或 `"cron"`（配合 `tz: "Asia/Shanghai"`）；
  - `sessionTarget: "isolated"` + `payload.kind: "agentTurn"` + `deliver: true` + `channel: "qqbot"` + `to: "{openid}"` 或 `"group:{group_openid}"`（禁止使用无法投递至 QQ 的 `systemEvent`）。
- **前置要求**：QQ 开放平台机器人必须已开通**主动消息权限**（否则触发 `40034102` 错误）。

### 2. `extensions/qqbot/skills/qqbot-media`（富媒体出站拦截协议）
- **核心原理**：纯文本标记与插件出站拦截器（`extensions/qqbot/src/outbound.ts` & `utils/payload.ts`）的协同协议。
  - Agent 在最终回复文本中按约定插入 `<qqimg>/绝对路径或URL</qqimg>` 标签，或输出结构化 `QQBOT_PAYLOAD:\n{"type":"media","mediaType":"image","source":"file|url","path":"...","caption":"..."}` JSON 块；
  - `outbound.ts` 在消息发送前正则拦截并解析上述标记，自动完成本地文件上传或远程图片拉取并作为 QQ 富媒体消息发出。
