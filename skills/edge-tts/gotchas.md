# Gotchas - Edge-TTS

这个文件记录 `edge-tts` 在真实使用中最容易踩的坑。开始执行前，优先用它校正默认路径。

## 1. 把长文直接塞进短文本脚本
- **现象**：把整篇文章原样作为命令行参数传给 `scripts/edge-tts-cn.py`。
- **问题**：命令行过长、不易转义，也更容易让一次请求失败。
- **改法**：长文、Markdown、知识库笔记统一改走 `scripts/markdown_to_podcast.py`。

## 2. 忘记 `uv run`
- **现象**：直接运行 `python scripts/edge-tts-cn.py ...`，然后报 `ModuleNotFoundError: edge_tts`。
- **问题**：项目依赖由 `uv` 管理，系统 Python 不保证有正确环境。
- **改法**：统一使用 `uv run python ...`，缺依赖时先运行 `uv sync --extra tts`。

## 3. 把 Telegram 气泡当普通 MP3
- **现象**：用户要 Telegram 原生语音气泡，却只生成了普通 MP3。
- **问题**：Telegram 语音气泡通常需要 `ogg` + opus，普通 MP3 只是音频文件，不是同一种交付物。
- **改法**：明确区分 `telegram_voice.py --format ogg` 和普通 MP3 输出。

## 4. 忽略联网前提
- **现象**：向用户承诺“本地就能离线跑”，结果执行时遇到连接错误。
- **问题**：Edge-TTS 依赖在线服务，不是离线 TTS 引擎。
- **改法**：一开始就声明需要联网；如果用户要求纯离线方案，不要触发这个 Skill。

## 5. 多说话人播客：`asyncio.Semaphore` 建在模块顶层（Python 3.9）
- **现象**：做双人播客时在模块顶层写 `sem = asyncio.Semaphore(4)`，再 `asyncio.run(main())`，全部段落报 `got Future <Future pending> attached to a different loop`。
- **问题**：Semaphore 在 import 时就绑定了当时的 event loop，`asyncio.run` 又新建了一个 loop，两者不匹配。
- **改法**：把 `asyncio.Semaphore(n)` 的创建**放进 async 函数内部**（进入 running loop 之后），或升级到 Python 3.10+。

## 6. 后台进程里 `python3` 可能解析到另一个解释器
- **现象**：前台 `python3 build.py` 能 `import edge_tts`；同一条命令被 Hermes 转成后台进程后报 `ModuleNotFoundError: No module named 'edge_tts'`。
- **问题**：后台进程的 PATH 可能把 Hermes tools 目录下的 python3 排到最前，`python3` 指向了没装 edge-tts 的解释器。
- **改法**：用**绝对路径**调解释器（本机实测可用 `/usr/bin/python3`），或先 `which -a python3` 逐个 `-c "import edge_tts"` 验一遍再跑。

## 7. Markdown 清理后几乎没正文
- **现象**：输入文件主要是 YAML、链接、代码块或模板文本，生成结果为空或内容很少。
- **问题**：`markdown_to_podcast.py` 会主动清理这些不适合朗读的内容。
- **改法**：先告诉用户清理后的正文不足，再确认是否改为朗读摘要、标题或人工整理后的正文。
