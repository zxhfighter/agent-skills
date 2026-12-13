# SVG Painter 最小评测集

这个评测集用于给 `svg-painter` 做最小回归验证，优先覆盖最容易回归的 4 类场景：

1. 特殊字符标题应被正确转义
2. 自定义尺寸应写入 `viewBox`
3. 小尺寸输出仍应保持合法 SVG
4. `-o` 文件输出应成功保存

每次修改 `SKILL.md` 或 `svg_painter.py` 后，至少回归这 4 个样本。

约定：每个 case 下方第一个 `json` 代码块是机器可读定义，`scripts/run_svg_painter_eval.py` 直接从这里读取样本。

## Case 1: 特殊字符标题

```json
{
  "case_id": "escaped-special-title",
  "description": "标题中的 & 和 < 应被安全转义，同时 SVG 仍可正常解析",
  "case_type": "stdout_positive",
  "style": "warm",
  "title": "A&B < Growth >",
  "width": 800,
  "height": 300,
  "expected_viewbox": "0 0 800 300",
  "expected_text_nodes": [
    "A&B < Growth >",
    "Warm Minimalist"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
请生成一张温暖极简风的 SVG，标题是 A&B < Growth >。
```

- `期望行为`: 输出合法 SVG，文本节点保留原始标题语义，不因 XML 特殊字符导致结构损坏

## Case 2: 自定义尺寸

```json
{
  "case_id": "custom-viewbox-size",
  "description": "指定宽高时应反映到 viewBox",
  "case_type": "stdout_positive",
  "style": "systemic",
  "title": "Scaled Diagram",
  "width": 960,
  "height": 360,
  "expected_viewbox": "0 0 960 360",
  "expected_text_nodes": [
    "// Scaled Diagram",
    "Systemic Vision"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
生成一张 systemic 风格 SVG，尺寸 960x360。
```

- `期望行为`: `viewBox` 与输入尺寸一致

## Case 3: 小尺寸输出

```json
{
  "case_id": "small-canvas-valid-svg",
  "description": "小尺寸画布仍应输出合法 SVG",
  "case_type": "stdout_positive",
  "style": "geometric",
  "title": "Compact",
  "width": 320,
  "height": 180,
  "expected_viewbox": "0 0 320 180",
  "expected_text_nodes": [
    "~ Compact",
    "Geometric Growth"
  ]
}
```

- `类型`: 边界例
- `用户输入`:

```text
生成一个较小尺寸的 geometric SVG，方便嵌入紧凑版面。
```

- `期望行为`: 输出仍是合法 SVG，且包含预期标题和 `viewBox`

## Case 4: 输出文件保存

```json
{
  "case_id": "output-file-success",
  "description": "传 -o 时应把完整 SVG 保存到文件",
  "case_type": "output_file_positive",
  "style": "systemic",
  "title": "Saved Diagram",
  "width": 800,
  "height": 300,
  "expected_viewbox": "0 0 800 300",
  "expected_text_nodes": [
    "// Saved Diagram",
    "Systemic Vision"
  ]
}
```

- `类型`: 正例
- `用户输入`:

```text
帮我生成一张 systemic 风格 SVG，并保存成文件。
```

- `期望行为`: 命令行输出保存提示，并把完整 SVG 写入目标文件

## 最小回归命令

如需快速手工回归，可执行：

```bash
uv run python skills/svg-painter/run_svg_painter_eval.py
```

如果只想跑单个 case：

```bash
uv run python skills/svg-painter/run_svg_painter_eval.py --case escaped-special-title
uv run python skills/svg-painter/run_svg_painter_eval.py --case output-file-success
```
