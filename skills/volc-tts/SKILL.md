---
name: volc-tts
description: >
  Use when the user needs to synthesize text into speech with Volcengine TTS,
  select a Volc voice ID, or generate an audio file from text with the repo's
  Volc scripts. Do not use for speech recognition, subtitle extraction, voice
  cloning training, or generic audio editing.
version: 1.1.0
author: SOLO Agent
metadata:
  hermes:
    tags: [tts, volcengine, audio, speech]
dependency:
  python:
    - requests>=2.31.0
    - python-dotenv>=1.2.2
  system:
    - ffmpeg
  env_vars:
    - VOLC_APPID
    - VOLC_ACCESS_TOKEN
    - VOLCENGINE_API_KEY
    - VOLC_RESOURCE_ID
    - VOLC_CLUSTER
  install_time: "~1 minute"
disable-model-invocation: true
---

# Volcengine TTS

使用仓库内的火山引擎 TTS 脚本把文本生成为音频文件。默认主路径是
`scripts/tts_unified_client.py`；仅在需要固定 V1 或调试 V3 时再改用专用脚本。

## 触发边界

### Use This Skill When

- 需要把文本合成为语音文件，例如 `mp3`
- 需要选择或确认火山引擎音色 ID
- 需要在 V1、V3、Seed-TTS 2.0 之间选择合适入口
- 需要排查火山引擎 TTS 调用失败、鉴权失败或资源 ID 不匹配问题

### Do NOT Use This Skill When

- 需要做语音识别、字幕提取、语音转文字
- 需要做人声克隆训练、数字人驱动或实时通话
- 需要做通用音频剪辑、混音、降噪、拼接
- 只有“帮我挑一个最好听的声音”这类模糊请求，但没有文本、输出格式或用途约束

## 默认工作流

### Step 1: 明确输入

先确认以下输入，不完整时先追问：

- `text`: 要合成的文本
- `output`: 输出文件路径，默认 `output.mp3`
- `voice`: 音色 ID；未指定时默认 `saturn_zh_male_tiancaitongzhuo_tob`
- `route`: 是否必须固定走 `unified`、`v1` 或 `v3`
- `format`: 输出格式，默认 `mp3`

### Step 2: 做前置检查

优先检查 Python 依赖和系统依赖：

```bash
uv run python -c "import requests, dotenv; print('python deps ok')"
ffmpeg -version >/dev/null && echo "ffmpeg ok" || echo "ffmpeg missing"
```

再检查环境变量：

- `VOLC_APPID` 必填
- `VOLC_ACCESS_TOKEN` 可覆盖 V1 主路径，也可作为 V3 的兼容鉴权
- `VOLCENGINE_API_KEY` 是 V3 / Seed-TTS 2.0 的推荐鉴权
- `VOLC_RESOURCE_ID` 只在需要显式覆盖路由时设置；如果主要使用统一客户端，默认不要在 `.env` 中固定它
- `VOLC_CLUSTER` 仅对 V1 生效，默认 `volcano_tts`

兼容变量名：

- `VOLC_APP_ID` 等价于 `VOLC_APPID`
- `VOLC_TOKEN` 等价于 `VOLC_ACCESS_TOKEN`
- `VOLC_API_KEY` 等价于 `VOLCENGINE_API_KEY`

缺少必需环境变量时，停止执行，并明确告诉用户缺了哪一个变量。

推荐配置：

- 使用 `scripts/tts_unified_client.py` 作为默认入口时，不要在 `.env` 中固定 `VOLC_RESOURCE_ID`
- 需要强制走 V3 且固定使用 2.0 音色时，再临时设置 `VOLC_RESOURCE_ID=seed-tts-2.0`
- 需要强制走 V1 或固定排查旧路线时，再临时设置 `VOLC_RESOURCE_ID=volc.service_type.10029`

### Step 3: 选择执行路径

默认使用统一客户端：

```bash
uv run python skills/volc-tts/scripts/tts_unified_client.py \
  --text "你好，我是 OpenClaw。" \
  --voice "saturn_zh_male_tiancaitongzhuo_tob" \
  --output output.mp3
```

只在以下情况切换脚本：

- 使用 `scripts/tts_client.py`：用户明确要求固定走 V1，或需要排查 V1 问题
- 使用 `scripts/tts_client_v3.py`：用户明确要求固定走 V3 / Seed-TTS 2.0，或需要排查 V3 问题

### Step 4: 校验结果

执行后至少确认以下事项：

- 输出文件存在且大小明显大于 0
- 控制台没有鉴权错误、HTTP 错误或 `No audio data`
- 如果走的是 V3 / Unified 且本机有 `ffmpeg`，输出文件可正常播放

## 路由规则

统一客户端的规则如下：

- 音色以 `bv` 或 `common` 开头时，优先走 V1
- 音色包含 `saturn`、`uranus`、`seed`、`vv_`、`tiancaitongzhuo` 时，优先路由到 `seed-tts-2.0`
- 其他情况默认走 `volc.service_type.10029`
- 只要设置了 `VOLC_RESOURCE_ID`，就覆盖自动路由

因此，统一客户端的推荐做法是：

- 平时不要在 `.env` 写死 `VOLC_RESOURCE_ID`
- 需要强制命中某条模型路线时，再用命令行临时覆盖

需要挑选音色时，再读取 `references/voices.md`。

## 可直接执行的命令

### 默认入口：统一客户端

```bash
uv run python skills/volc-tts/scripts/tts_unified_client.py \
  --text "你好，这是统一客户端测试。" \
  --voice "saturn_zh_male_tiancaitongzhuo_tob" \
  --speed 1.0 \
  --pitch 1.0 \
  --volume 1.0 \
  --output unified-test.mp3
```

### 固定走 V1

```bash
env VOLC_RESOURCE_ID='volc.service_type.10029' \
uv run python skills/volc-tts/scripts/tts_client.py \
  --text "你好，这是 V1 联调测试。" \
  --voice "zh_male_beijingxiaoye_emo_v2_mars_bigtts" \
  --output v1-test.mp3
```

### 固定走 V3 / Seed-TTS 2.0

```bash
env VOLC_RESOURCE_ID='seed-tts-2.0' \
uv run python skills/volc-tts/scripts/tts_client_v3.py \
  --text "你好，这是 V3 联调测试。" \
  --voice "zh_female_vv_uranus_bigtts" \
  --output v3-test.mp3
```

### 运行仓库内测试

单元测试：

```bash
uv run pytest skills/volc-tts/scripts/test_tts_clients.py -q
```

集成测试：

```bash
uv run pytest -m integration skills/volc-tts/scripts/test_tts_integration.py -q
```

## Input / Output Contract

### Input

- `text: string`，必填，待合成文本
- `output?: string`，可选，输出文件路径，默认 `output.mp3`
- `voice?: string`，可选，音色 ID
- `speed?: float`，可选，默认 `1.0`
- `pitch?: float`，可选，默认 `1.0`；统一客户端与 V3 入口可直接传入
- `volume?: float`，可选，默认 `1.0`
- `rate?: int`，可选，采样率，默认 `24000`
- `format?: string`，可选，默认 `mp3`

### Output

- 成功时：写出音频文件，并输出成功信息如 `Success: output.mp3` 或 `Saved: output.mp3`
- 失败时：输出可读错误信息，包含脚本入口、HTTP 状态、鉴权缺失或 API 返回错误
- 向用户回报时，至少带上：
  - 使用的脚本
  - 使用的音色
  - 是否显式设置了 `VOLC_RESOURCE_ID`
  - 生成的文件路径

## On Failure

- 缺少 `VOLC_APPID`：立即停止，要求补齐 `VOLC_APPID` 或兼容变量 `VOLC_APP_ID`
- 缺少 V1 鉴权：提示补齐 `VOLC_ACCESS_TOKEN` 或兼容变量 `VOLC_TOKEN`
- 缺少 V3 鉴权：优先提示 `VOLCENGINE_API_KEY`，兼容接受 `VOLC_ACCESS_TOKEN`
- HTTP / API 报错：保留原始错误文本，不要自行解释成“网络偶发问题”
- 输出文件不存在或为空：只重试一次；若仍失败，停止并报告当前脚本、音色、资源 ID
- `ffmpeg` 不可用：允许继续产出原始音频，但必须提醒“未完成重编码，播放兼容性可能下降”

## Pitfalls

- 不要把这个 Skill 用在 ASR、字幕提取或语音转文字任务上；它只覆盖 TTS
- 不要默认把 `tts_client.py` 当成“通用入口”；默认主路径是 `tts_unified_client.py`
- 不要忽略已设置的 `VOLC_RESOURCE_ID`；它会直接覆盖自动路由，容易导致“明明换了音色却仍走旧资源”
- 不要假设 `tts_client.py --mode ws` 可以用；当前脚本明确写了 WebSocket 模式未实现
- 不要把“音色名”和“资源 ID”混为一谈；排错时必须同时记录两者

## 已验证组合

- V1：`resource_id=volc.service_type.10029`，`voice_type=zh_male_beijingxiaoye_emo_v2_mars_bigtts`
- V3：`resource_id=seed-tts-2.0`，`speaker=zh_female_vv_uranus_bigtts`
- Unified 默认音色：`saturn_zh_male_tiancaitongzhuo_tob`
