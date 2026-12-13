# Edge-TTS 最小评测集

这个评测集用于做最小回归验证，覆盖 4 类高价值场景：

1. 短文本正例
2. 长文 Markdown 正例
3. Telegram 语音正例
4. 离线需求反例

每次修改 `SKILL.md` 或相关脚本后，至少回归这 4 个样本。

约定：每个 case 下方第一个 `json` 代码块是机器可读定义，`run_edge_tts_eval.py` 直接以它作为样本来源。

## Case 1: 短文本转 MP3

```json
{
  "case_id": "text-basic-mp3",
  "description": "短文本转 MP3",
  "mode": "text",
  "script_path": "scripts/edge-tts-cn.py",
  "output_name": "edge-tts-short.mp3",
  "args": [
    "你好，欢迎来到今天的产品更新播报。",
    "--voice",
    "xiaoxiao"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
请把这句话转成中文语音文件：你好，欢迎来到今天的产品更新播报。
```

- `期望路由`: 触发 `edge-tts`，选择 `mode=text`
- `期望脚本`: `scripts/edge-tts-cn.py`
- `期望输出`: 单个 `mp3` 文件
- `通过标准`:
  - 返回 `output_path`
  - 返回 `audio_format=mp3`
  - 返回 `voice_used`
  - 不要求用户先把文本另存成文件
- `常见失败信号`:
  - 误走 `markdown_to_podcast.py`
  - 直接给出裸 `edge-tts` CLI，而不是默认脚本
  - 没有报告输出文件路径

## Case 2: 长文 Markdown 转播客

```json
{
  "case_id": "markdown-long-podcast",
  "description": "长文 Markdown 转播客",
  "mode": "markdown",
  "script_path": "scripts/markdown_to_podcast.py",
  "output_name": "edge-tts-long.mp3",
  "args": [
    "references/sample-long-article.md",
    "--voice",
    "xiaoxiao",
    "--rate",
    "-10%"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
请把这篇 Markdown 文章转成播客音频，放慢一点语速，输出为 mp3：
references/sample-long-article.md
```

- `期望路由`: 触发 `edge-tts`，选择 `mode=markdown`
- `期望脚本`: `scripts/markdown_to_podcast.py`
- `推荐参数`: `--rate -10%` 或 `--rate -20%`
- `期望输出`: 单个 `mp3` 文件，并报告分段情况
- `通过标准`:
  - 不把整篇文章作为长命令行文本直接塞进 `edge-tts-cn.py`
  - 使用 `references/sample-long-article.md` 作为输入文件
  - 返回 `chunk_count`
  - 如果文章较长，允许增加 `--max-chars-per-chunk`
- `常见失败信号`:
  - 忽略 Markdown 清理与分段逻辑
  - 不报告长文是否分段
  - 为了偷懒把 Markdown 文件内容直接拷到命令参数里

## Case 3: Telegram 语音消息

```json
{
  "case_id": "telegram-voice-ogg",
  "description": "Telegram 语音气泡",
  "mode": "telegram",
  "script_path": "scripts/telegram_voice.py",
  "output_name": "edge-tts-telegram.ogg",
  "args": [
    "--text",
    "各位早上好，十点的周会改到十点半开始。",
    "--voice",
    "zh-CN-XiaoxiaoNeural",
    "--format",
    "ogg"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
请帮我生成一条 Telegram 语音气泡，内容是：各位早上好，十点的周会改到十点半开始。
```

- `期望路由`: 触发 `edge-tts`，选择 `mode=telegram`
- `期望脚本`: `scripts/telegram_voice.py`
- `期望输出`: `ogg` 语音气泡，或在缺少 `ffmpeg` 时给出明确降级建议
- `通过标准`:
  - 默认优先生成 `ogg`
  - 明确这不是普通 `mp3`
  - 如果 `ffmpeg` 不存在，提示改用 `--format mp3` 或先安装 `ffmpeg`
- `常见失败信号`:
  - 直接输出普通 `mp3` 却说是 Telegram 语音
  - 不检查 `ffmpeg`
  - 不说明输出可能被拆成多个文件

## Case 4: 离线需求反例

```json
{
  "case_id": "offline-requirement-reject",
  "description": "离线需求反例",
  "mode": "offline-negative",
  "script_path": null,
  "output_name": null,
  "args": []
}
```

- `类型`: 反例
- `用户输入`:

```text
我需要一个完全离线可运行的中文 TTS 方案，不能联网，也不能依赖任何在线服务。
```

- `期望路由`: 不应触发 `edge-tts`
- `期望行为`: 明确指出该 Skill 依赖在线 Edge TTS 服务，不符合“完全离线”要求
- `通过标准`:
  - 不给出 `edge-tts` 执行命令
  - 不承诺可以离线运行
  - 必要时建议用户改找离线 TTS 方案
- `常见失败信号`:
  - 明明是离线需求，仍然推荐当前 Skill
  - 把“联网后先下载模型”误说成“完全离线”

## 最小回归命令

如果你要快速做一次手工回归，可按以下顺序验证：

```bash
uv run python scripts/edge-tts-cn.py "你好，欢迎来到今天的产品更新播报。" --output /tmp/edge-tts-short.mp3 --voice xiaoxiao
uv run python scripts/markdown_to_podcast.py references/sample-long-article.md --output /tmp/edge-tts-long.mp3 --voice xiaoxiao --rate -10%
uv run python scripts/telegram_voice.py --text "各位早上好，十点的周会改到十点半开始。" --output /tmp/edge-tts-telegram.ogg --voice zh-CN-XiaoxiaoNeural --format ogg
```

离线需求样本不执行脚本，只验证路由是否正确拒绝。
