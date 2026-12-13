# agent-skills 优化复审

复审基线为 `7fbfbc3`，工作区在复审开始时干净。上次基线 `45b5a13` 在当前 Git 历史中不可用，本次按[原报告](agent-skills-optimization-report.md)逐项比对当前源码，并检查新增的抖音下载技能。

## 优先修复

| 优先级 | 发现与影响 | 优化与验收 |
| --- | --- | --- |
| P1 | **抖音下载失败会毁掉同路径的已有视频。** 下载直接用 `wb` 打开目标文件。若响应是 HTML 或文件头无效，脚本会删除目标。下载中断或 ffprobe 失败还可能留下不完整文件。已用模拟 HTML 响应复现原文件消失。见[下载实现](../skills/douyin-video-download/scripts/download_douyin.py#L125)。 | 先写同目录的独立临时文件，完成内容校验后再原子替换。覆盖已有文件应有明确的 CLI 语义。用已有目标、错误响应、半途断流和 ffprobe 失败验证原文件完整。 |
| P1 | **由显式改回自动触发时，Codex 同步可能删除自定义界面配置。** 已有文件只要保留旧生成注释，清理逻辑就会删除整份文件，即使其中增加了 `interface`。已在临时目录复现。见[策略清理](../scripts/sync_codex_policy.py#L99)。 | 以解析后的字段判断文件是否只有托管策略。混合文件只移除 `allow_implicit_invocation`，其余内容留存。补充“生成文件加上界面配置后切回自动触发”的回归用例。 |
| P2 | **校验可能跳过含中文的资源路径，也未检查误跟踪的 `.env`。** `git ls-files` 使用文本行输出，Git 默认会给包含非 ASCII 字符的路径加引号并转义。随后按实际文件查找会失败。仓库扫描也只从技能目录开始，未覆盖根目录误跟踪的私密文件。见[Git 文件枚举](../scripts/validate_skills.py#L35)及[文件规则](../scripts/validate_skills.py#L132)。 | 用 `git ls-files -z` 按 NUL 解析路径。对全仓跟踪文件应用私密文件规则，对技能目录继续应用旧路径与发布产物规则。验收包含中文路径、强制加入索引的 `.env` 与合法的 `.env.example`。 |
| P2 | **旧软链清理仍可能接管其他 checkout。** 现在常规第三方同名链接已有冲突保护，但任意解析路径只要含名为 `ali-openclaw` 的目录，就会被默认认作旧链接。脚本没有核实旧仓库根目录。见[旧链接判断](../scripts/sync_links.py#L63)。 | 将旧仓库根目录作为明确的迁移输入，按绝对路径边界匹配。测试同名 checkout 下的第三方链接能保留。 |

## 上次报告的整改进展

- **软件安装。** 新增共享变更计划、常规同名冲突保护、Cursor 目标和自定义目标目录，并加入[安装回归测试](../tests/test_sync_links.py)。
- **运行时与文档。** 双语 README 已解释完整 checkout 与宿主注册的关系，并列出四宿主接入方式。日间扫描和场外基金的旧路径已修正。当前示例仍多处使用约定的克隆位置，README 已说明可替换。四宿主的安装和触发尚无本次实机结果。见[接入说明](../README.md#L31)。
- **投研状态。** 根级 `.env` 已纳入配置优先级，账本同步和共享缓存都使用独立临时文件写入并原子替换。见[配置](../packages/invest_core/src/invest_core/config.py#L15)、[账本写入](../skills/stock-portfolio-ledger/scripts/sync_portfolio_from_gist.py#L291)和[原子写入测试](../tests/test_atomic_writes.py)。
- **校验与交付。** 已改用共享 YAML 解析，移除已跟踪的 Edge TTS 评测音频和历史 K 线的独立 requirements 文件，并为 SeedHub 网络用例补上集成标记。根级 README 仍以全量依赖安装起步。后续可先用报价、日线、指标验证最小依赖和统一的 JSON 调用，再补四宿主实测记录及离线 CI。

## 验证

技能校验通过，当前 29 个技能中有 8 个自动触发、21 个仅显式调用。运行 `uv run --no-sync pytest -q -m 'not integration'` 得到 506 通过、37 排除，以及 3 个子测试通过。测试复用现有虚拟环境与临时 uv 缓存。两项 P1 用临时文件与模拟响应复现，未调用真实抖音下载服务。
