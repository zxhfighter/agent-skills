---
name: youtube-transcript
description: >
  Use when the user wants to fetch YouTube subtitles or transcript text from a video URL or video ID,
  list available caption languages, or retrieve transcript text in a preferred language order.
  Supports direct YouTube URLs, short URLs, shorts URLs, and raw video IDs.
  Do not use for summarization-only requests that do not need the transcript itself, or for non-YouTube videos.
---

# Fetching YouTube Transcripts

Fetch YouTube subtitles with `youtube-transcript-api` as the default path and RapidAPI as a fallback.
Use the provided script instead of ad hoc scraping because it already normalizes YouTube URLs into video IDs,
supports language priority, and returns a stable JSON structure.

## Use This Skill When

- 用户提供 YouTube 链接或视频 ID，并明确要字幕、逐字稿、caption、subtitle。
- 用户想先查看某个视频有哪些可用字幕语言。
- 用户想按语言优先级获取字幕，例如先中文、再英文。
- 用户需要纯文本字幕或结构化 JSON 字幕片段。

## Do Not Use This Skill When

- 用户只想要摘要、要点或内容分析，但不需要原始字幕文本。
- 目标不是 YouTube 视频。
- 用户需要下载整段视频、音频或封面图，这不是当前 Skill 的职责。
- 用户需要登录态、年龄验证或浏览器自动化能力来访问受限视频。

## Inputs

Input:

- `video: string`
  - 支持以下任一格式：
  - 完整链接：`https://www.youtube.com/watch?v=<id>`
  - 短链接：`https://youtu.be/<id>`
  - Shorts 链接：`https://www.youtube.com/shorts/<id>`
  - Embed 链接：`https://www.youtube.com/embed/<id>`
  - 原始视频 ID：`ZacjOVVgoLY`
- `languages?: string[]`
  - 语言优先级，默认 `["en"]`
  - 示例：`["zh", "en"]`
- `text_only?: boolean`
  - 仅输出拼接后的字幕文本
- `list_transcripts?: boolean`
  - 列出所有可用字幕语言，而不是抓取正文
- `use_rapidapi?: boolean`
  - 强制走 RapidAPI，不先尝试 `youtube-transcript-api`

Output:

- `success: boolean`
- `video_id: string`
- `transcript?: object[]`
- `text?: string`
- `source?: "youtube-transcript-api" | "rapidapi"`
- `language?: string`
- `language_code?: string`
- `is_generated?: boolean`
- `transcripts?: object[]`
- `error?: string`

## Default Workflow

按这个顺序执行，不要跳步：

- Step 1：识别输入。
  - 优先接受用户给出的 YouTube URL 或视频 ID。
  - 如果是 URL，先归一化为视频 ID。
- Step 2：判断用户目标。
  - 如果用户要“有哪些字幕”，使用 `--list-transcripts`。
  - 如果用户要正文字幕，使用默认抓取路径。
- Step 3：执行默认命令。
  - 返回 JSON：

```bash
uv run python skills/youtube-transcript/scripts/fetch_transcript.py --video 'https://www.youtube.com/watch?v=ZacjOVVgoLY'
```

  - 返回纯文本：

```bash
uv run python skills/youtube-transcript/scripts/fetch_transcript.py --video 'https://www.youtube.com/watch?v=ZacjOVVgoLY' --text-only
```

  - 指定语言优先级：

```bash
uv run python skills/youtube-transcript/scripts/fetch_transcript.py --video 'https://www.youtube.com/watch?v=ZacjOVVgoLY' --languages zh en
```

  - 列出可用字幕：

```bash
uv run python skills/youtube-transcript/scripts/fetch_transcript.py --video 'https://www.youtube.com/watch?v=ZacjOVVgoLY' --list-transcripts
```

- Step 4：只在必要时切换到 RapidAPI。
  - 默认先尝试 `youtube-transcript-api`
  - 只有默认路径失败，或用户显式要求时，才使用 `--use-rapidapi`
- Step 5：返回结果。
  - 成功时返回字幕正文或可用语言列表。
  - 失败时返回明确错误，不要伪造字幕内容。

## Shell Pitfall

- 当命令里带有完整 YouTube URL 时，始终用单引号包住 URL。
- 原因：zsh 会把 `?` 当作通配符，不加引号可能直接报 `no matches found`。

## Data Sources

### Primary Path

使用 `youtube-transcript-api`：

- 无需 API Key
- 支持语言优先级
- 支持列出可用字幕
- 适合作为默认路径

### Fallback Path

使用 RapidAPI：

- 仅在默认路径失败或用户强制要求时使用
- 需要 `RAPIDAPI_KEY`
- 通过环境变量或 `.env` 配置

## Configuration

推荐在 Skill 目录或工作目录中提供环境变量：

```bash
RAPIDAPI_KEY="your-rapidapi-key"
RAPIDAPI_HOST="youtube-transcript3.p.rapidapi.com"
```

`.env.example` 只是示例，不应包含真实密钥。

## Result Contract

成功抓取字幕时，至少返回：

```json
{
  "video_id": "ZacjOVVgoLY",
  "success": true,
  "transcript": [
    {
      "text": "First line of transcript",
      "start": 0.0,
      "duration": 5.2
    }
  ],
  "text": "First line of transcript",
  "source": "youtube-transcript-api",
  "language": "English",
  "language_code": "en",
  "is_generated": false
}
```

列出可用字幕时，返回：

```json
{
  "video_id": "ZacjOVVgoLY",
  "success": true,
  "transcripts": [
    {
      "language": "English",
      "language_code": "en",
      "is_generated": false,
      "is_translatable": true
    }
  ]
}
```

失败时，返回：

```json
{
  "video_id": "ZacjOVVgoLY",
  "success": false,
  "error": "No transcript available for this video"
}
```

## On Failure

- 输入不是合法 YouTube URL 或视频 ID：
  - 立即停止
  - 返回 `Invalid YouTube URL or video ID`
- 视频无字幕：
  - 返回明确失败
  - 不编造任何字幕文本
- 请求的语言不存在：
  - 按语言优先级继续尝试下一个语言
  - 如果都失败，返回真实错误
- `youtube-transcript-api` 失败：
  - 如果配置了 `RAPIDAPI_KEY`，允许回退到 RapidAPI
  - 如果没配置，明确说明无法回退
- 受限视频、私有视频、地区限制、年龄限制：
  - 返回真实错误
  - 不承诺当前 Skill 能绕过平台限制

## Pitfalls

- 用户贴的是完整 YouTube URL，但脚本命令只按 ID 写。
  - 修复：统一使用 `--video`，同时支持 URL 和 ID。
- 用户只说“帮我总结这个视频”，并没有明确要字幕。
  - 修复：先判断是否真的需要 transcript，不要误触发当前 Skill。
- `RAPIDAPI_KEY` 没配置时仍强行走 RapidAPI。
  - 修复：先走默认路径；只有在配置存在时才把 RapidAPI 当兜底。
- zsh 下直接粘贴未加引号的 YouTube URL。
  - 修复：命令中的 URL 始终单引号包裹。
- 用户给的不是 YouTube 链接。
  - 修复：立即拒绝，避免把任意 URL 当成视频 ID。

## Agent Code

```python
from scripts.fetch_transcript import fetch_transcript, list_available_transcripts

result = fetch_transcript("https://www.youtube.com/watch?v=ZacjOVVgoLY", languages=["zh", "en"])
print(result["text"])

available = list_available_transcripts("https://youtu.be/ZacjOVVgoLY")
print(available["transcripts"])
```

## Validation

修改脚本或 Skill 后，至少回归：

```bash
uv run pytest skills/youtube-transcript/tests -q
```
