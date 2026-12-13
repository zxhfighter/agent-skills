---
name: edge-tts
description: >
  Use when the user needs to convert Chinese text or Markdown articles into spoken
  audio with Microsoft Edge TTS, including MP3 narration, podcast-style output,
  or Telegram voice messages. Not for speech recognition, timestamped dubbing,
  offline synthesis, or requests that require zero-network execution.
version: 1.1.0
author: OpenClaw Agent
license: MIT
user-invocable: true
metadata:
  tags:
    - tts
    - chinese
    - audio
    - podcast
dependency:
  python:
    - edge-tts>=6.1.0
  system:
    - ffmpeg (optional, required for `scripts/telegram_voice.py --format ogg`)
  install_time: ~2 minutes
disable-model-invocation: true
---

# Edge-TTS 中文语音合成

## 目标
使用 Microsoft Edge 的在线 TTS 服务，把中文文本转换为可直接交付的语音文件。默认优先走 repo 内现成脚本，不要临时自由拼命令。

## 何时使用
在以下情况触发：

- 用户要把中文文本转成 MP3 语音
- 用户要把 Markdown 文章、知识库笔记转成播客式音频
- 用户要生成 Telegram 语音气泡或可发送的短语音
- 用户明确提到 Edge-TTS、中文配音、中文朗读、文本转语音

## 何时不要使用
在以下情况不要触发：

- 用户需要语音识别、字幕对齐、时间戳、逐句标注
- 用户要求完全离线合成
- 用户需要复杂 SSML、角色配音、多说话人对话编排
- 用户只是想查看音色列表，不需要生成音频；此时可只读取 `references/voice-aliases.md`

## 输入
Input:

- `mode`: `text` | `markdown` | `telegram`
- `text`?: 直接合成的短文本
- `input_file`?: Markdown 文件路径
- `output_file`?: 输出文件路径
- `voice`?: 语音别名或完整 voice id，默认 `xiaoxiao`
- `rate`?: 语速，默认 `+0%`
- `volume`?: 音量，默认 `+0%`
- `pitch`?: 音调，默认 `+0Hz`
- `format`?: `mp3` | `ogg`，仅 `telegram` 模式需要，默认 `ogg`

如果输入是长文章、Markdown 或知识库文件，不要把整篇内容直接塞进命令行参数，改用 `markdown` 模式。

## 输出
Output:

- `output_path`: 生成文件的绝对或相对路径
- `audio_format`: `mp3` | `ogg`
- `voice_used`: 实际使用的 voice id
- `chunk_count`?: 长文分段数；仅 `markdown` 或超长 `telegram` 文本适用
- `notes`?: 例如输出是否被自动清洗、是否被拆分为多个文件

如果失败，明确返回失败原因和下一步建议，不要只抛原始异常。

## 前置检查
先执行以下检查，再决定是否开始：

```bash
uv sync --extra tts
uv run python -c "import edge_tts; print('edge-tts ready')"
```

只有在 `telegram` 模式且输出 `ogg` 时，才额外检查：

```bash
ffmpeg -version
```

如果依赖检查失败，停止执行并告知用户缺少什么。

## 默认工作流

### Step 1: 识别任务类型
根据输入选择唯一默认路径：

- 短文本、单段播报、快速试听 -> `scripts/edge-tts-cn.py`
- Markdown 文件、知识库文章、长文播客 -> `scripts/markdown_to_podcast.py`
- Telegram 语音气泡 -> `scripts/telegram_voice.py`

不要默认调用裸 `edge-tts` CLI，除非用户明确要求原生命令。

### Step 2: 选择语音与参数
默认规则：

- 默认语音使用 `xiaoxiao`
- 用户要男声时使用 `yunjian`
- 用户要更稳、更清晰的长文播报时，优先把 `rate` 调到 `-10%` 或 `-20%`

语音别名与建议场景见 `references/voice-aliases.md`。

### Step 3: 执行对应脚本

#### 模式 A: 短文本
```bash
uv run python scripts/edge-tts-cn.py "你好，欢迎使用中文语音合成" --output output.mp3 --voice xiaoxiao --rate +0%
```

#### 模式 B: Markdown 转播客
```bash
uv run python scripts/markdown_to_podcast.py article.md --output article.mp3 --voice xiaoxiao --rate -10%
```

当文章很长或上次长文失败时，增加：

```bash
uv run python scripts/markdown_to_podcast.py article.md --output article.mp3 --voice xiaoxiao --rate -10% --max-chars-per-chunk 1200
```

#### 模式 D: 双人/多人播客
多说话人（如双人对话播客）用 `scripts/two_host_podcast.py`：先写成 JSON 对话稿，再逐段合成、用 ffmpeg 拼接。

```bash
# dialogue.json: {"title":"...","segments":[{"s":"M","t":"..."},{"s":"F","t":"..."}]}
/usr/bin/python3 scripts/two_host_podcast.py dialogue.json out.mp3
```

- 每个说话人可配不同 voice / rate / pitch，制造对话感（默认 M=云扬 略慢，F=晓晓 略快）
- 段间插入约 0.3s 静音，避免换人时黏连
- 必须用带 `edge_tts` 的**绝对路径解释器**，且 `asyncio.Semaphore` 要建在 async 函数内（见 `gotchas.md` 第 5、6 条）
- 交付长音频（>10min）优先发 mp3 音频文件（可拖动进度条），而非 Telegram 语音气泡

#### 模式 C: Telegram 语音气泡
```bash
uv run python scripts/telegram_voice.py --text "您好，这是一条测试语音" --output telegram.ogg --voice zh-CN-XiaoxiaoNeural --rate +5% --format ogg
```

如果只需要普通音频文件而不是语音气泡，可改为：

```bash
uv run python scripts/telegram_voice.py --text "您好，这是一条测试语音" --output telegram.mp3 --voice zh-CN-XiaoxiaoNeural --format mp3
```

## 执行后验证
每次执行后至少确认：

1. 输出文件存在且非空
2. 输出格式与用户要求一致
3. 报告实际使用的语音、语速和输出路径
4. 长文模式下，报告是否发生分段

## 失败策略
On Failure:

- `edge_tts` 未安装：提示用户先运行 `uv sync --extra tts`，然后重新执行
- 网络或 SSL 失败：明确说明 Edge-TTS 依赖联网，建议检查代理、网络或稍后重试
- Markdown 清理后为空：提示输入文件主要是代码块、链接或元数据，没有可朗读正文
- `ffmpeg` 不存在：仅在 `telegram --format ogg` 场景报错，并建议改用 `--format mp3` 或先安装 `ffmpeg`
- 文本过长导致执行不稳：切换到 `scripts/markdown_to_podcast.py` 或降低 `--max-chars-per-chunk`

## 评审约束

- 不要把超长文本直接塞给 `scripts/edge-tts-cn.py`
- 不要承诺离线可用；这个 Skill 依赖在线服务
- 不要把 Telegram 气泡和普通 MP3 输出混为一谈
- 不要把人类教程、更新日志、未来规划塞进主路径

## 最小评测集
每次修改后，至少回归以下 4 类场景：

1. 短文本转 MP3
2. 长文 Markdown 转播客
3. Telegram 语音气泡
4. 完全离线需求的拒绝路由

样本与通过标准见 `references/minimal-eval-suite.md`。

## 参考文件

- 语音别名与推荐场景：`references/voice-aliases.md`
- 高频坑位与失败模式：`gotchas.md`
- 最小回归样本：`references/minimal-eval-suite.md`
- 长文样例输入：`references/sample-long-article.md`

## 默认输出模板

```markdown
## TTS Result
- output_path: ...
- audio_format: ...
- voice_used: ...
- chunk_count: ...
- notes: ...
```
