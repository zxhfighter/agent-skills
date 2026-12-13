# PaddleOCR Doc Parsing 最小评测集

这个评测集用于给 `paddleocr-doc-parsing` 做最小回归验证，优先覆盖最容易回归的 8 类场景：

1. 本地图片解析正例
2. 远程 PDF URL 解析正例
3. 缺少环境变量失败例
4. API 无 Markdown 时回退 JSON 的边界例
5. 本地 PDF 解析正例
6. 远程 URL 下载失败例
7. PaddleOCR API HTTP 错误例
8. `-o` 输出文件保存成功例

每次修改 `SKILL.md` 或 `scripts/paddleocr_parse.py` 后，至少回归这 8 个样本。

约定：每个 case 下方第一个 `json` 代码块是机器可读定义，`scripts/run_paddleocr_doc_parsing_eval.py` 直接从这里读取样本。

## Case 1: 本地图片解析成功

```json
{
  "case_id": "local-image-markdown-success",
  "description": "本地图片应输出 markdown 文本",
  "case_type": "parse_positive",
  "input_source": "fixtures/local-image.png",
  "input_type": "image",
  "mock_mode": "markdown_success",
  "expected_output_contains": [
    "# OCR Result",
    "Invoice Total"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
帮我解析这张本地截图，直接输出识别出的 markdown 文本。
```

- `期望路由`: 触发 `paddleocr-doc-parsing`
- `期望行为`: 读取本地图片，调用 API，并输出 markdown 文本

## Case 2: 远程 PDF URL 解析成功

```json
{
  "case_id": "remote-pdf-markdown-success",
  "description": "远程 PDF URL 应走下载后解析路径",
  "case_type": "parse_positive",
  "input_source": "https://example.com/report.pdf",
  "input_type": "pdf",
  "mock_mode": "markdown_success",
  "expected_output_contains": [
    "# OCR Result",
    "Invoice Total"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
帮我解析这个 PDF 链接，并输出 markdown 结果。
```

- `期望路由`: 触发 `paddleocr-doc-parsing`
- `期望行为`: 先下载远程 PDF，再调用 PaddleOCR API

## Case 3: 缺少环境变量应立即失败

```json
{
  "case_id": "missing-env-vars-fail-fast",
  "description": "缺少 API 配置时应立即停止",
  "case_type": "config_failure",
  "input_source": "fixtures/local-image.png",
  "input_type": "image",
  "expected_error_contains": "PADDLEOCR_API_URL and PADDLEOCR_ACCESS_TOKEN environment variables must be set."
}
```

- `类型`: 失败例
- `用户输入`:

```text
帮我解析这张图片，但当前环境还没配 PaddleOCR API。
```

- `期望路由`: 可以触发当前 skill
- `期望行为`: 立即失败，不继续读文件或发请求

## Case 4: 无 markdown 时回退 JSON

```json
{
  "case_id": "fallback-to-json-when-markdown-missing",
  "description": "返回结构没有 markdown.text 时应回退输出完整 JSON",
  "case_type": "fallback_positive",
  "input_source": "fixtures/local-image.png",
  "input_type": "image",
  "mock_mode": "json_fallback",
  "expected_output_contains": [
    "\"layoutParsingResults\"",
    "\"plainText\""
  ]
}
```

- `类型`: 边界例
- `用户输入`:

```text
解析这张图片。如果接口没给 markdown，就把完整结果打印出来。
```

- `期望路由`: 触发 `paddleocr-doc-parsing`
- `期望行为`: 不输出空字符串，回退打印完整 JSON

## Case 5: 本地 PDF 解析成功

```json
{
  "case_id": "local-pdf-markdown-success",
  "description": "本地 PDF 应输出 markdown 文本",
  "case_type": "parse_positive",
  "input_source": "fixtures/local-document.pdf",
  "input_type": "pdf",
  "mock_mode": "markdown_success",
  "expected_output_contains": [
    "# OCR Result",
    "Invoice Total"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
帮我解析这个本地 PDF，直接输出 markdown。
```

- `期望路由`: 触发 `paddleocr-doc-parsing`
- `期望行为`: 以 `pdf` 类型发起解析，并输出 markdown

## Case 6: 远程 URL 下载失败

```json
{
  "case_id": "remote-download-http-error",
  "description": "远程输入下载失败时应明确返回错误",
  "case_type": "download_failure",
  "input_source": "https://example.com/missing.pdf",
  "input_type": "pdf",
  "mock_mode": "download_http_error",
  "expected_error_contains": "HTTP Error"
}
```

- `类型`: 失败例
- `用户输入`:

```text
帮我解析这个远程 PDF，但是下载链接已经失效。
```

- `期望路由`: 触发 `paddleocr-doc-parsing`
- `期望行为`: 下载层失败时立即报错，不继续请求 PaddleOCR API

## Case 7: PaddleOCR API HTTP 错误

```json
{
  "case_id": "api-http-error-fails-cleanly",
  "description": "PaddleOCR API 返回 HTTP 错误时应打印错误和响应体",
  "case_type": "api_failure",
  "input_source": "fixtures/local-image.png",
  "input_type": "image",
  "mock_mode": "api_http_error",
  "expected_error_contains": "HTTP Error"
}
```

- `类型`: 失败例
- `用户输入`:

```text
帮我解析这张图片，但 PaddleOCR 服务端当前返回 500。
```

- `期望路由`: 触发 `paddleocr-doc-parsing`
- `期望行为`: 失败退出，并打印 HTTP 错误及响应体

## Case 8: 输出文件保存成功

```json
{
  "case_id": "output-json-file-success",
  "description": "传 -o 时应保存完整 JSON 文件",
  "case_type": "output_file_positive",
  "input_source": "fixtures/local-image.png",
  "input_type": "image",
  "mock_mode": "markdown_success",
  "expected_output_contains": [
    "Result saved to"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
帮我解析这张图片，并把完整 JSON 结果保存到文件。
```

- `期望路由`: 触发 `paddleocr-doc-parsing`
- `期望行为`: 创建输出文件并保存完整 JSON，而不是只打印 markdown

## 最小回归命令

如需快速手工回归，可执行：

```bash
uv run python skills/paddleocr-doc-parsing/scripts/run_paddleocr_doc_parsing_eval.py
```

如果只想跑单个 case：

```bash
uv run python skills/paddleocr-doc-parsing/scripts/run_paddleocr_doc_parsing_eval.py --case local-image-markdown-success
uv run python skills/paddleocr-doc-parsing/scripts/run_paddleocr_doc_parsing_eval.py --case fallback-to-json-when-markdown-missing
```
