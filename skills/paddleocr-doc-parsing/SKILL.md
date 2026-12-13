---
name: paddleocr-doc-parsing
description: >
  Use when the user wants to parse a local or remote image/PDF document with a PaddleOCR API and extract
  structured OCR or layout parsing results, especially Markdown text from images, scans, and PDFs.
  Supports local file paths and direct http/https URLs. Do not use for browser-based scraping, general web reading,
  or OCR tasks when the PaddleOCR API endpoint and token are not configured.
disable-model-invocation: true
---

# Parsing Documents With PaddleOCR

使用外部 PaddleOCR API 解析图片和 PDF 文档，并提取结构化结果。
默认输出识别出的 Markdown 文本；如果指定 `-o`，则保存完整 JSON 响应。

## Use This Skill When

- 用户要解析扫描件、图片、截图或 PDF 文档。
- 用户已经有 PaddleOCR API 服务可用。
- 用户想提取 OCR 文本、版面解析结果或 Markdown 结构化输出。
- 输入是本地文件路径，或可直接下载的 `http/https` 文档 URL。

## Do Not Use This Skill When

- 用户想抓取普通网页正文，应使用网页抓取类 skill。
- 用户没有可用的 PaddleOCR API 地址或访问令牌。
- 任务需要浏览器自动化、登录态或复杂交互。
- 用户只是想要文本摘要，而不需要先做 OCR / 文档解析。

## Inputs

Input:

- `input: string`
  - 支持本地文件路径
  - 支持远程 `http/https` URL
- `type?: "image" | "pdf"`
  - 默认 `image`
  - PDF 必须显式传 `-t pdf`
- `output?: string`
  - 可选，保存完整 JSON 响应到文件
- `use_doc_orientation_classify?: boolean`
- `use_doc_unwarping?: boolean`
- `use_chart_recognition?: boolean`

Output:

- `stdout`
  - 默认输出解析得到的 Markdown 文本
- `json file`
  - 当传 `-o` 时，保存完整 API JSON 响应

## Configuration

推荐使用技能目录内的 `.env` 文件：

```bash
PADDLEOCR_API_URL="https://your-paddleocr-api/layout-parsing"
PADDLEOCR_ACCESS_TOKEN="your-access-token"
```

脚本会优先读取：

1. `skills/paddleocr-doc-parsing/.env`
2. 当前工作目录中的环境变量

也可以直接导出环境变量：

```bash
export PADDLEOCR_API_URL="https://your-paddleocr-api/layout-parsing"
export PADDLEOCR_ACCESS_TOKEN="your-access-token"
```

## Default Workflow

按以下顺序执行：

- Step 1：确认 API 配置存在。
  - 缺少 `PADDLEOCR_API_URL` 或 `PADDLEOCR_ACCESS_TOKEN` 时立即停止
- Step 2：识别输入来源。
  - 如果是本地路径，读取文件字节
  - 如果是 `http/https` URL，先下载文档内容
- Step 3：确定文件类型。
  - 图片默认 `image`
  - PDF 必须显式用 `-t pdf`
- Step 4：构造请求并发送到 PaddleOCR API。
  - 自动带重试
  - 超时时间 30 秒
- Step 5：处理结果。
  - 默认从 `layoutParsingResults[].markdown.text` 中提取 Markdown 输出
  - 如果没有 Markdown 结果，回退打印完整 JSON

## Commands

解析本地图片：

```bash
uv run python skills/paddleocr-doc-parsing/scripts/paddleocr_parse.py path/to/image.jpg
```

解析本地 PDF：

```bash
uv run python skills/paddleocr-doc-parsing/scripts/paddleocr_parse.py -t pdf path/to/document.pdf
```

解析远程图片 URL：

```bash
uv run python skills/paddleocr-doc-parsing/scripts/paddleocr_parse.py 'https://example.com/image.jpg'
```

保存完整 JSON：

```bash
uv run python skills/paddleocr-doc-parsing/scripts/paddleocr_parse.py -o result.json path/to/image.jpg
```

启用额外识别选项：

```bash
uv run python skills/paddleocr-doc-parsing/scripts/paddleocr_parse.py \
  --use-doc-orientation-classify \
  --use-doc-unwarping \
  --use-chart-recognition \
  path/to/image.jpg
```

## Result Contract

默认情况下：

- 如果 API 返回 `layoutParsingResults[].markdown.text`，输出拼接后的 Markdown 文本
- 如果结果结构不符合预期，输出完整 JSON 以便排查

当传 `-o` 时：

- 将完整 API 响应保存为 UTF-8 JSON 文件

## On Failure

- 缺少环境变量：
  - 立即停止
  - 返回 `PADDLEOCR_API_URL and PADDLEOCR_ACCESS_TOKEN environment variables must be set.`
- 本地文件不存在：
  - 立即停止
  - 返回明确文件不存在错误
- 远程 URL 下载失败：
  - 返回下载层的 HTTP / connection 错误
- PaddleOCR API 返回 HTTP 错误：
  - 打印状态错误
  - 如有响应体，一并打印响应体
- 请求超时：
  - 返回 `Request timed out after 30 seconds`
- 返回结构缺少 Markdown：
  - 不要报成功 Markdown
  - 回退输出完整 JSON

## Pitfalls

- 参数说明写了支持 URL，但脚本实际只支持本地文件。
  - 修复：脚本现已同时支持本地路径和远程 `http/https` URL。
- API 返回了结构化 JSON，但没有 `markdown.text`。
  - 修复：回退输出完整 JSON，而不是空输出。
- 用户给 PDF 却忘了传 `-t pdf`。
  - 修复：在执行前确认文档类型，PDF 显式传参。
- 只配置了 API 地址，没有配置 token。
  - 修复：两个环境变量缺一不可，缺失时立即停止。

## Validation

修改脚本或 Skill 后，至少回归：

```bash
uv run pytest skills/paddleocr-doc-parsing -q
```

如需运行最小评测集：

```bash
uv run python skills/paddleocr-doc-parsing/scripts/run_paddleocr_doc_parsing_eval.py
```
