---
name: svg-to-image
description: >
  Use when the user wants to convert a local SVG file or a directory of local SVG files into PNG or JPG/JPEG,
  especially for export, sharing, thumbnails, print assets, or batch rasterization. Supports width, height, scale,
  dpi, jpg quality, png background color, simple SVG optimization, caching, and batch directory conversion.
  Do not use for editing SVG content, remote URL fetching, or vector-preserving export.
disable-model-invocation: true
---

# Converting SVG To Raster Images

将本地 SVG 文件转换为 PNG 或 JPG/JPEG。
当前 skill 提供两个入口：单文件转换 `scripts/convert.py`，以及目录批量转换 `scripts/batch_convert.py`。

## Use This Skill When

- 用户要把本地 SVG 导出为 PNG。
- 用户要把本地 SVG 导出为 JPG/JPEG。
- 用户需要指定宽高、缩放比例或 DPI。
- 用户要批量转换目录中的多个 SVG。
- 用户希望复用缓存，加快重复导出。

## Do Not Use This Skill When

- 用户要编辑、生成或美化 SVG，本 skill 只负责转换。
- 用户给的是远程 URL，而不是本地 SVG 文件。
- 用户要保留矢量格式，本 skill 输出的是位图。
- 用户要完整的元数据处理、only-optimize 工作流或高级抗锯齿渲染控制。

## Inputs

Input:

- `input: string`
  - 本地 SVG 文件路径
- `output?: string`
  - 可选，输出图片路径
- `format?: "png" | "jpg" | "jpeg"`
  - 默认 `png`
- `width?: int`
- `height?: int`
- `scale?: float`
  - 默认 `3.0` CLI，函数默认 `1.0`
  - 必须大于 `0`
- `dpi?: int`
  - 默认 `300` CLI，函数默认 `96`
  - 必须大于 `0`
- `background?: string`
  - PNG 可直接传背景色
  - JPG 未指定时会自动用白底
- `quality?: int`
  - 仅 JPG/JPEG 有效
  - 必须在 `0-100` 之间
- `optimize?: boolean`
  - 转换前做简单 SVG 文本压缩
- `no-cache?: boolean`
  - CLI 下禁用缓存
- 中文文本兜底
  - 如果 SVG 中检测到 CJK 文本，会自动利用 `fc-list` 检测系统实际可用的 CJK 字体
  - 将 SVG 中不可用的字体名**直接替换**为系统可用的最优先字体（而非追加到列表末尾）
  - 这是因为 CairoSVG/pango 不会跨字体族做 CJK 字形 fallback，追加到后面无效

批量模式输入：

- `input_dir: string`
- `output_dir?: string`
  - 默认 `./output`
- `recursive?: boolean`
  - 是否递归处理子目录

Output:

- 单文件模式返回输出图片路径
- 批量模式输出统计摘要，并在目标目录生成图片文件

## Default Workflow

- Step 1：校验输入路径和参数。
  - 输入文件必须存在
  - `scale`、`dpi`、`quality` 必须合法
- Step 2：读取 SVG 内容。
- Step 3：如启用 `optimize`，先做轻量文本压缩。
- Step 4：如果 SVG 包含中文文本，自动注入 CJK fallback 字体栈。
- Step 5：根据输入内容和参数生成缓存键。
  - 如果命中缓存且输出路径不同，会复制缓存结果到指定路径
- Step 6：执行转换。
  - `png` 直接用 CairoSVG 输出
  - `jpg/jpeg` 先转临时 PNG，再用 Pillow 写成 JPEG
- Step 7：返回输出路径；批量模式则持续处理所有文件并输出汇总。

## Commands

安装依赖：

```bash
uv sync --extra image --extra dev
```

如果本机缺少系统 `cairo` 动态库，仍然需要先安装系统依赖。

操作系统差异：

- Linux：
  - 默认通常没有中文字体
  - 必须先安装 `cairo` 和至少一种中文字体包，再测试中文 SVG
- macOS：
  - 系统通常自带 `PingFang SC`、`Songti SC`、`Hiragino Sans` 等中文字体
  - SVG 中应优先使用这些系统字体名称
- Windows：
  - 系统通常自带 `Microsoft YaHei`、`SimHei` 等中文字体
  - SVG 中应优先使用这些系统字体名称

在 macOS 上通常使用：

```bash
brew install cairo
```

如果运行在 Docker 中，还需要在镜像里显式安装中文字体包；否则容器内通常只有基础西文字体。

单文件转换：

```bash
uv run python skills/svg-to-image/scripts/convert.py skills/svg-to-image/test-svg.svg --output output.png
```

转换为 JPG：

```bash
uv run python skills/svg-to-image/scripts/convert.py skills/svg-to-image/test-svg.svg --format jpg --quality 90
```

指定尺寸和 DPI：

```bash
uv run python skills/svg-to-image/scripts/convert.py skills/svg-to-image/test-svg.svg --width 1200 --height 630 --dpi 300
```

批量转换目录：

```bash
uv run python skills/svg-to-image/scripts/batch_convert.py ./svg_folder/ --output_dir ./output/
```

递归批量转换：

```bash
uv run python skills/svg-to-image/scripts/batch_convert.py ./svg_folder/ --output_dir ./output/ --recursive
```

## macOS 快速路径：系统自带的 `rsvg-convert`

如果只是"把 SVG 快点变成 PNG"。本机已装 `rsvg-convert`（`/usr/local/bin/rsvg-convert`），
直接用，**不需要** `uv sync --extra image`，也不需要 cairo/cairosvg：

```bash
rsvg-convert -w 800  -h 420   in.svg -o out-1x.png
rsvg-convert -w 3200 -h 1680  in.svg -o out-4x.png   # 同一源文件可出任意尺寸，矢量不糊
```

实测（macOS 14）：中文标题正常渲染，无豆腐块（走系统 PingFang 兜底），渐变/描边/圆点标记均正确。

仍然用本 skill 的 `convert.py` 的场景：需要 JPG/`--quality`/`--dpi`/目录批量/缓存/不可用字体名替换兜底时。

核验：`sips -g pixelWidth -g pixelHeight out.png` 看实际分辨率 —— 命令不报错不等于尺寸对。

## 相关路线（分工，避免重复造轮子）

- **本 skill**：SVG → 位图，只管转换，不改内容。
- `svg-painter` / `openclaw-imports/svg-illustrator`：**创作**原生 SVG 插画。
- `financial-indicator-viz`：HTML/ECharts → 浏览器截图出图，适合数据图表与信息图。

## Result Contract

- 输出文件路径应与目标格式一致。
- 显式指定 `--output` 时，不应因为缓存命中而返回其他路径。
- 递归批量转换时应保留相对目录结构。
- 非递归批量转换时，应在输出目录下生成 `文件名.格式`。
- 中文 SVG 如存在不可靠字体声明，应自动补充 CJK fallback 字体栈。

## On Failure

- 缺少 `cairosvg`：
  - 立即失败
  - 提示使用 `uv add cairosvg`
- 输入文件不存在：
  - 返回明确 `FileNotFoundError`
- 参数非法：
  - 返回 `ValueError`
- JPEG 需要 Pillow 但未安装：
  - 当前实现会退回 PNG 临时文件并打印 warning
- 单个批量任务失败：
  - 继续处理其他文件
  - 最终汇总成功和失败数量

## Known Limits

- 只支持本地文件，不支持 URL。
- `antialias` 参数当前只参与日志与缓存键，不直接改变 CairoSVG 渲染算法。
- 文档中过去提到的元数据处理和 `only-optimize` 流程，当前实现并不支持。
- 中文字体替换逻辑依赖 `fc-list` 命令；若环境中 `fc-list` 不可用，会退回至预定义候选列表（第一个存在的将生效）。
- 最终仍依赖系统至少安装了一种可用的中文字体；在无中文字体的环境（如最简化 Linux / Docker）中仍会出现方块字。

## Validation

修改脚本或 Skill 后，至少回归：

```bash
uv run pytest skills/svg-to-image -q
```
