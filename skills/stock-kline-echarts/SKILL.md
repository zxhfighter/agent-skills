---
name: stock-kline-echarts
description: >
  Use when user asks for K-line chart visualization, interactive stock chart,
  stock technical analysis chart, or needs to generate HTML chart with MA/MACD/Volume.
  Renders professional K-line charts with ECharts for interactive analysis.
version: 1.4.0
author: OpenClaw
dependency:
  python:
    - pandas>=2.0.0
  system: []
  env_vars: []
  internal:
    - invest_core.kline_service
    - invest_core.kline_chart_service
    - invest_core.data_utils.kline_loader
  api:
    - qt.gtimg.cn (腾讯财经 - K线数据主源)
metadata:
  hermes:
    tags: [stock, chart, echarts, visualization, kline, technical-analysis]
    related_skills: [stock-historical-kline, stock-indicators-lake, stock-deep-dive-report]
  last_updated: 2026-05-26
disable-model-invocation: true
---

# stock-kline-echarts K 线图表渲染技能

使用 ECharts 渲染专业级股票技术分析图。前端渲染，数据量小，交互流畅。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
uv run python -c "import pandas; print('✅ 环境就绪')"

# 2. 验证 core 核心模块是否存在
uv run python -c "from invest_core.kline_service import *; from invest_core.kline_chart_service import *; from invest_core.data_utils.kline_loader import *; print('✅ core 模块就绪')"

# 3. 运行技能级 preflight 校验
uv run python skills/stock-kline-echarts/scripts/validate_stock_kline_echarts.py \
  --symbol 600519 --market AUTO --period day --limit 100 --output kline.html --source api

# 4. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **图表完整性** | 必须包含主图（K线+MA+BOLL）、成交量、MACD 三个部分 |
| **交互性** | 支持缩放、拖拽、十字光标 |
| **文件格式** | 输出为独立的 HTML 文件，可直接在浏览器打开 |
| **数据源灵活** | 支持 API/file/stdin 三种数据来源 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| ModuleNotFoundError: invest_core.* | 1. 确认已执行 `uv sync --extra all`<br>2. 使用仓库 uv 环境运行 | 改用 `uv run --project ~/projects/agent-skills python ...` |
| 数据为空 | 1. 检查股票代码是否正确<br>2. 检查 API 可用性 | 使用 `stock-historical-kline` 重新获取数据 |
| HTML 打不开 | 检查浏览器是否支持 ECharts | 现代浏览器均支持，建议 Chrome/Firefox |

---

## 核心能力

- **主图**：K 线蜡烛图 + MA 均线 (MA5/MA10/MA30) + 布林带 (UP/MB/DN)
- **副图 1**：成交量柱状图（红绿配色）
- **副图 2**：MACD 指标（DIF/DEA + 柱状）
- **交互**：支持缩放、拖拽、十字光标
- **多数据源**：支持 API、文件、stdin 三种数据获取方式

---

## 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `symbol` | string | 条件 | - | 股票代码（如 `600519`, `AAPL`），`--source api` 时必填 |
| `--market` | string | 否 | AUTO | 市场类型 (`CN`, `HK`, `US`, `AUTO`) |
| `--period` | string | 否 | day | K 线周期 (`day`, `week`, `month`) |
| `--limit` | int | 否 | 100 | 数据点数 |
| `--output` | string | 否 | kline.html | 输出文件路径 |
| `--source` | string | 否 | api | 数据来源 (`api`/`file`/`stdin`) |
| `--data-file` | string | 否 | - | 当 `--source file` 时，指定 JSON 文件路径 |

---

## 调用示例

### 方式一：从 API 获取（默认）

```bash
# 生成贵州茅台 K 线图
uv run python skills/stock-kline-echarts/scripts/render_kline.py 600519

# 查看最近 50 周的周线
uv run python skills/stock-kline-echarts/scripts/render_kline.py 600519 --period week --limit 50

# 美股
uv run python skills/stock-kline-echarts/scripts/render_kline.py AAPL --market US
```

### 方式二：从本地文件读取

```bash
# 先用 historical-kline 获取数据保存为 JSON
uv run python skills/stock-historical-kline/scripts/fetch_kline.py 600519 --limit 100 --output json > kline.json

# 用 echarts 渲染
uv run python skills/stock-kline-echarts/scripts/render_kline.py 600519 --source file --data-file kline.json
```

### 方式三：从 stdin 管道输入

```bash
# 从 historical-kline 获取数据并传给 echarts
uv run python skills/stock-historical-kline/scripts/fetch_kline.py 600519 --output json | \
uv run python skills/stock-kline-echarts/scripts/render_kline.py 600519 --source stdin
```

---

## Python API 调用

```python
from invest_core.kline_chart_service import generate_kline_chart_html, write_kline_chart_html
import pandas as pd

# 方式一：直接生成 HTML 字符串
df = pd.DataFrame([...])  # 包含 Date, Open, Close, High, Low, Volume
html = generate_kline_chart_html("600519", "day", df)

# 方式二：写入 HTML 文件
write_kline_chart_html("600519", "day", df, output_file="kline.html")
```

---

## 数据依赖

当 `--source api` 时，内部调用 `invest_core.kline_service.fetch_kline_dataframe()` 获取 K 线数据；图表 HTML 由 `invest_core.kline_chart_service` 生成。

| 依赖 | 用途 |
|------|------|
| `invest_core.kline_service` | 获取 K 线数据 |
| `invest_core.kline_chart_service` | 生成 ECharts HTML |
| `invest_core.data_utils.kline_loader` | 加载 file/stdin 数据 |

---

## 与其他技能的关系

| 技能 | 关系 | 说明 |
|------|------|------|
| `stock-historical-kline` | 上游数据源 | 本技能调用获取原始 K 线数据 |
| `stock-indicators-lake` | 数据协作 | 可组合使用，indicators 提供技术指标叠加 |
| `stock-deep-dive-report` | 集成使用 | 深度报告可嵌入本技能生成的图表 |

---

## Minimal Eval Suite

Use `references/minimal-eval-suite.md` as the regression source of truth for this skill.

Run the full minimal suite after changing `SKILL.md` or `scripts/render_kline.py`:

```bash
uv run python skills/stock-kline-echarts/scripts/run_stock_kline_echarts_eval.py
```

Run a preflight check before real chart rendering:

```bash
uv run python skills/stock-kline-echarts/scripts/validate_stock_kline_echarts.py \
  --symbol 600519 --market AUTO --period day --limit 100 --output kline.html --source api
```

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. 美股数据不完整
> - **坑位表现**：腾讯 API 对美股仅返回最近 2 个交易日数据，无法生成完整近一年 K 线图。
> - **防范对策**：对于美股，建议通过其他渠道获取历史数据保存为 JSON 后，使用 `--source file` 方式传入本地数据绘图。
>
> ### 2. A股/港股数据正常
> - **说明**：腾讯 API 对 A股和港股支持良好，可以正常获取数百个交易日的历史数据，满足绘图需求。
>
> ### 3. HTML 文件体积
> - **坑位表现**：数据量过大时生成的 HTML 文件体积较大。
> - **防范对策**：根据需要设置合适的 `--limit`，避免获取过多数据点。
>
> ### 4. 浏览器兼容性问题
> - **坑位表现**：生成的 HTML 在某些旧版浏览器中可能无法正常显示。
> - **防范对策**：建议使用现代浏览器（Chrome、Firefox、Edge、Safari）打开。
