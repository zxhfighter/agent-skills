---
name: svg-painter
description: >
  Use when the user wants native inline SVG illustrations for articles, concepts, technical documents,
  architecture diagrams, timelines, or growth models, especially when the result should render directly in Markdown
  or Obsidian without external image files. Do not use for bitmap image generation, photo-realistic artwork,
  or complex auto-layout diagram editors.
metadata:
  openclaw:
    requires:
      anyBins: ["python3"]
disable-model-invocation: true
---

# Painting Native SVG Illustrations

使用原生 SVG 为文章、概念说明和技术文档生成可直接内嵌的插画或结构图。
默认产物是单个 `<svg>` 字符串，可直接放进 Markdown 或保存为 `.svg` 文件。

## Use This Skill When

- 用户需要原生 SVG，而不是 PNG、JPG 或外部图片链接。
- 用户要给文章、概念、架构、流程、时间线或增长模型配一张轻量插图。
- 用户希望结果能直接嵌入 Markdown、Obsidian 或静态文档。
- 用户接受模板化视觉风格，并允许在现有模板基础上调整标题和尺寸。

## Do Not Use This Skill When

- 用户要照片级图片、写实插画或 AI 文生图。
- 用户要复杂自动布局、完整 Mermaid/C4 语义建模或大型流程编排。
- 用户只需要文本解释，不需要可视化输出。
- 用户要交互式前端图表，而不是静态 SVG。

## Inputs

Input:

- `style?: "systemic" | "warm" | "geometric"`
  - 默认 `systemic`
- `title?: string`
  - 默认 `Demo`
- `width?: int`
  - 默认 `800`
- `height?: int`
  - 默认 `300`
- `output?: string`
  - 可选，保存到 `.svg` 文件

Output:

- `stdout`
  - 默认输出完整 SVG 字符串
- `file`
  - 如果传 `-o/--output`，保存生成结果到指定路径

## Visual Styles

- `systemic`
  - 适合架构图、技术说明、系统视图
  - 深色背景、网格、节点连接、发光强调
- `warm`
  - 适合文章配图、概念卡片、轻量说明
  - 明亮背景、有机曲线、留白感更强
- `geometric`
  - 适合增长模型、趋势概念、抽象结构图
  - 深色背景、几何节点、脉冲和柱状增长元素

## Default Workflow

- Step 1：判断任务是否适合模板型 SVG。
  - 如果需要的是照片、复杂画布或浏览器渲染，不使用此 skill
- Step 2：选择最匹配的视觉风格。
  - `systemic` 对应架构/流程
  - `warm` 对应概念/文章
  - `geometric` 对应增长/趋势
- Step 3：确定标题和尺寸。
  - 标题会自动做 XML 转义
  - 尺寸会影响最终 `viewBox`
- Step 4：输出结果。
  - 默认打印 `<svg>`
  - 如用户明确要文件，则传 `-o`

## Commands

安装依赖：

```bash
cd skills/svg-painter
uv sync --extra dev
```

生成系统化架构图：

```bash
uv run python skills/svg-painter/svg_painter.py --style systemic --title "API Gateway"
```

生成温暖极简配图：

```bash
uv run python skills/svg-painter/svg_painter.py --style warm --title "Growth"
```

生成几何增长图并指定尺寸：

```bash
uv run python skills/svg-painter/svg_painter.py --style geometric --title "Investment" --width 960 --height 360
```

保存到文件：

```bash
uv run python skills/svg-painter/svg_painter.py --style systemic -o output.svg
```

## Python API

```python
from svg_painter import create_systemic_template, create_warm_template, create_geometric_template
from snippets import EXAMPLES, SVGSnippet

svg = create_systemic_template("My Architecture", width=960, height=360)
example = EXAMPLES["architecture"]
node = SVGSnippet.node(100, 100, "Server")
arrow = SVGSnippet.arrow((50, 50), (100, 100))
```

## Result Contract

- 返回值始终应是合法 SVG XML 字符串。
- 根节点必须包含 `xmlns="http://www.w3.org/2000/svg"`。
- 根节点必须包含 `viewBox`。
- 文本内容必须可被 XML 解析，不能因标题中的 `&`、`<` 等字符破坏结构。

## Rendering Rules

- 不要把最终 `<svg>` 放进 Markdown 代码块，否则不会渲染。
- 不要包在 Obsidian callout / blockquote 里。
- SVG 前后保留空行，避免 Markdown 渲染器吞并标签。
- 优先使用轻量原生 SVG 元素，避免过重的外部滤镜。

## On Failure

- 命令参数非法：
  - 让 argparse 直接报错并退出
- 文件输出失败：
  - 立即停止，并把 Python 异常抛给调用方
- 用户输入超出模板能力：
  - 不要硬拼复杂图形
  - 明确告知当前 skill 更适合模板化 SVG，而不是完整图形编辑器

## Validation

修改脚本或 Skill 后，至少回归：

```bash
uv run pytest skills/svg-painter -q
```

如需运行最小评测集：

```bash
uv run python skills/svg-painter/run_svg_painter_eval.py
```
