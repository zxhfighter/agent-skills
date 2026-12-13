# agent-skills 架构与技能优化报告

审查基线为提交 `45b5a13`。检查覆盖 28 个技能的目录、触发配置与调用说明，并重点抽查安装脚本、共享投研包、跨技能调用和离线测试入口。以下宿主判断基于仓库配置和本地复现，四个客户端的实际发现、触发和插件安装仍需实机验证。

## 结论

保留扁平 `skills/<name>/`、根级 uv workspace 和共享 `invest_core`。这三层已经分别解决技能发现、Python 依赖集中和投研逻辑复用。当前最值得修的是**技能被发现之后，能否从任意工作目录用正确的运行时执行，以及安装过程是否会影响已有技能**。先打通这条链路，再压缩技能正文、统一输出契约，收益高于重组目录。

## 优先修复

| 优先级 | 发现与影响 | 优化方向与验收 |
| --- | --- | --- |
| P1 | **软链同步会覆盖第三方同名技能。** [sync_links.py](../scripts/sync_links.py#L52) 用路径子串判断归属，随后对名称匹配且目标不同的软链直接执行删除和重建。在临时宿主目录中，第三方 `example` 链接被改指本仓库。相邻目录前缀与相对软链也容易被归属判断误判。 | 以链接所在目录解析相对目标，并按规范化路径检查是否位于受管理的技能目录。归属未知的同名链接报告冲突，显式迁移才接管旧链接。让 dry-run 和执行共用变更计划，覆盖同名外链、失效链接、相对链接和二次同步。 |
| P1 | **技能发现与运行环境没有闭环。** README 推荐按需安装技能，但 [stock-realtime-quote](../skills/stock-realtime-quote/SKILL.md#L157) 依赖固定克隆目录，[stock-daytime-scanner](../skills/stock-daytime-scanner/SKILL.md#L45) 仍指向迁移前路径，[china-otc-fund-analysis](../skills/china-otc-fund-analysis/SKILL.md#L39) 还调用 Hermes 的旧脚本。[stock-daily-review](../skills/stock-daily-review/scripts/daily_review.py#L19) 通过路径注入寻找同仓代码，使单技能复制与软链安装的运行条件不同。 | 以完整 checkout 作为共享运行时，宿主安装负责注册技能。文档统一给出可配置的 checkout 路径，并用绝对脚本路径和 `uv run --project` 调用。把确实需要跨技能复用的代码放入 `invest_core`，保留各技能 CLI。用非仓库工作目录测试复制与软链两种安装形态，每种至少成功执行一个无网络入口。 |
| P1 | **离线测试命令仍选中真实网络用例。** SeedHub 的三个网络用例只检查 `SKIP_INTEGRATION`，[pytest 配置](../pyproject.toml#L64) 和 [README](../README.md#L98) 则以 `integration` marker 区分测试。默认筛选运行进入了 [SeedHub 集成测试](../skills/seedhub/tests/test_integration.py#L18)。 | 为三个网络测试补统一 marker，保留同文件中的纯文本测试。增加离线 CI 入口，在临时目录测试安装并阻断外网请求。验收时直接运行仓库约定的测试命令，无需额外环境变量。 |
| P1 | **持仓配置说明与运行行为不一致。** README 让用户复制根级 `.env` 并设置 `INVEST_DATA_DIR`，[配置代码](../packages/invest_core/src/invest_core/config.py#L18) 则直接读进程环境变量。按示例只编辑文件，投研入口可能仍读取默认目录。 | 统一配置优先级并选定一种用法。最小改动是文档统一要求显式传入环境变量，并保留 CLI 路径参数。验收用临时数据目录，从仓库内外运行相同入口，确认读取、写入和历史归档均使用指定目录。 |
| P1 | **账本同步可能在多 Agent 并发时留下不完整快照。** [Gist 拉取脚本](../skills/stock-portfolio-ledger/scripts/sync_portfolio_from_gist.py#L228) 使用秒级备份名，再直接覆盖账本文件。读取恰逢写入或进程中断时可能读到截断 JSON。同一秒内的同步还可能复用备份文件名。这是源码推断。 | 用目标目录下的独立临时文件写入后原子替换，备份使用唯一名称。有冲突时再按路径串行化同步。验收用并发读写和写入失败模拟验证，旧快照或新快照始终可解析。 |

## 第二阶段优化

### 把跨宿主兼容做成可验证的安装契约

根级 [plugin.json](../plugin.json)、[Cursor 清单](../.cursor-plugin/plugin.json) 和 [Antigravity 指南](harness/antigravity.md) 已提供接入基础，但 [软链同步脚本](../scripts/sync_links.py#L21) 只覆盖 Gemini、Claude、Codex，README 也缺少按宿主列出的验收结果。建议补一张四宿主矩阵，分别记录安装入口、作用域、显式调用办法、自动触发策略和运行时定位。每个宿主用临时配置或测试项目验证四件事：能发现技能、能显式调用重型技能、普通请求不会误触发重型技能、能执行带共享依赖的脚本。安装路径和调用形式以实机结果为准。

### 让校验与发布覆盖实际失败模式

- **解析和同步用同一套 YAML 规则。** [校验脚本](../scripts/validate_skills.py#L25) 用正则提取字段，已复现空折叠描述被解析为字符串 `>`。[Codex 同步脚本](../scripts/sync_codex_policy.py#L49) 又按固定文本判断策略，并会整文件重写显式技能的 `openai.yaml`，以后增加界面元数据时容易丢字段。建议共享 YAML 解析，验证名称与目录对应、描述非空和触发标记类型。同步只管理策略字段，并保留人工配置。
- **区分开发目录与已跟踪产物。** [校验脚本](../scripts/validate_skills.py#L73) 遍历工作目录，按 README 安装 Web 技能本地依赖之后，`node_modules` 会触发报错。同时，Git 已跟踪 [Edge TTS 的三个评测音频](../skills/edge-tts/tmp-eval-output/)，约 2.6 MiB，目录名没有命中规则。建议对 Git 跟踪文件校验私密文件及运行产物，再独立验证交付包内容。确认音频用途后，将可再生音频移出版本管理，或者作为明确命名的必要测试夹具维护。
- **把全量安装与按需安装分开说明。** [根级 pyproject](../pyproject.toml#L8) 默认依赖 `invest-core`，其 [包声明](../packages/invest_core/pyproject.toml) 又会引入 pandas、NumPy 等，意味着轻量媒体任务也可能建立投研环境。README 还推荐直接装 `all`。先记录每个技能实际所需的 uv extra、系统二进制和凭证，再基于干净环境测最小安装。将 [历史 K 线的 requirements.txt](../skills/stock-historical-kline/requirements.txt) 归并到 workspace 的依赖契约，锁文件作为可复现安装的基线。

### 按使用场景收敛技能说明与输出

| 技能组 | 观察 | 优化方向 |
| --- | --- | --- |
| 报价、日线、指标、体检、日报与深度研报 | 公开 CLI 已有机器输出，但 `--json`、`--json-only` 的使用约定分散。28 份正文共 5,542 行，报价、日线、指标每份超过 270 行。 | 保留 CLI 兼容别名，为新调用统一推荐一个纯 JSON 参数。约定 stdout 只输出结果、stderr 输出诊断，并明确失败与部分数据的表示。优先把长样例和排障移至 `references/`，正文保留何时调用、依赖、标准命令和简明输出契约。 |
| 账本与盘后任务 | [账本技能](../skills/stock-portfolio-ledger/SKILL.md#L29) 的流程包含远端同步和本地快照更新，跟查持仓或读取历史的副作用不同。共享 [缓存模块](../packages/invest_core/src/invest_core/cache.py#L38) 的同键写入又共用一个临时文件。 | 文档和 CLI 明确标出查阅、刷新、覆盖归档三类操作。持仓查询优先使用可识别时效的已有快照，刷新作为单独操作。缓存写入使用各进程独立的临时文件，测同键并发时的最终文件完整性。 |
| 网页、字幕、OCR 与语音 | [Web](../skills/web-to-markdown/SKILL.md) 的触发描述直接点名 Codex，并与 YouTube 专用字幕存在入口交集。各媒体工具的凭证、系统依赖和输出文件位置各有约定。 | 让描述按用户意图分工。字幕交给 YouTube 专用技能，页面正文交给通用网页技能。统一记录环境检查、凭证来源、输出位置和可预期的降级方式，避免把某个宿主的工具名写成执行前提。 |
| SVG、录屏、部署和 Telegram | 依赖本机组件或外部服务的步骤较多，例如 [PinMe 文档](../skills/pinme-deploy/SKILL.md#L63) 预期缺少 CLI 时全局安装，而部署本身属于外部写入。 | 各技能提供确定的本地环境检查。把依赖安装、生成预览和外部发布列成不同命令，Agent 可以根据用户请求直接选择对应入口。 |

[现有架构总览](skills-architecture-report/00-总览与Agent无缝接入指南.md) 记录的是旧 OpenClaw 仓库的 178 个技能。建议标为迁移历史，并从 README 链接当前清单和四宿主矩阵。目录名、触发模式与计数可从 frontmatter 生成，业务场景说明继续人工维护。

## 建议实施顺序

1. 修复软链归属判断、旧调用路径、持仓配置说明和 SeedHub marker。用临时宿主目录、临时持仓目录和仓库外工作目录验收。
2. 修复持仓原子写入。完善 YAML 校验、发布产物校验和离线 CI，再记录四宿主的真实安装结果。
3. 以报价 → 历史 K 线 → 指标为第一条组合链，验证最小依赖、纯 JSON 输出和按需加载。验证通过后再推广到深度研报与媒体技能。

## 验证记录

- 仓库校验通过，识别出 28 个技能，其中 8 个配置为自动触发、20 个配置为仅显式调用。
- 默认 uv 缓存受当前沙箱限制，验证改用临时 uv 缓存目录，并通过 `--no-sync` 使用现有虚拟环境。此次结果未覆盖干净环境依赖安装。
- 默认筛选共 492 通过、34 排除，耗时 51.72 秒，其中包含三个 SeedHub 网络用例。加入 `SKIP_INTEGRATION=1` 后，`pytest -m 'not integration'` 得到 489 通过、3 跳过、34 排除，另有 3 个子测试通过。两条 Pydantic 弃用警告来自 [投研数据模型](../packages/invest_core/src/invest_core/types.py#L29)。
- 临时目录复现确认两项缺陷：同步会替换第三方同名软链，空折叠描述会被当作非空字段。真实宿主配置和个人账本未用于复现。
