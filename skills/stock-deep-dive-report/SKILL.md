---
name: stock-deep-dive-report
description: >
  Use when user asks for comprehensive stock research report, in-depth company analysis,
  institutional-grade investment report, or full analysis covering business model,
  fundamentals, technicals, risks and recommendations. Generates structured HTML
  reports with K-line visualization.
version: 2.3.0
author: 猎风者
dependency:
  python:
    - pandas>=2.0.0
  system: []
  env_vars: []
  internal:
    - invest_core.kline_service
    - invest_core.data_utils.kline_loader
  external:
    - ~/.local/share/agent-skills/invest/portfolio.json (可选，用于持仓相关建议)
  api:
    - qt.gtimg.cn (腾讯财经 - K线数据主源)
    - hq.sinajs.cn (新浪财经 - 备用源)
metadata:
  hermes:
    tags: [stock, research, deep-dive, institutional, fundamental, analysis, report]
    related_skills: [stock-health-check, stock-daily-review, stock-indicators-lake, stock-portfolio-ledger]
  last_updated: 2026-05-26
disable-model-invocation: true
---

# stock-deep-dive-report 机构级深度投研报告技能

该技能将数据采集、指标计算、可视化建模整合，为用户提供完整的股票深度研究报告。支持机构级脱水数据、产业链透视、竞对雷达和持仓优化建议。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
uv run python -c "import pandas; print('✅ 环境就绪')"

# 2. 验证 core 核心模块是否存在
uv run python -c "from invest_core.kline_service import *; from invest_core.data_utils.kline_loader import *; print('✅ core 模块就绪')"

# 3. 运行技能级 preflight 校验
uv run python skills/stock-deep-dive-report/scripts/validate_deep_dive_report.py \
  --config skills/stock-deep-dive-report/scripts/config_example.json

# 4. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **完整性** | 必须包含公司概况、基本面分析、K线可视化、技术面、消息面、风险评估、投资建议七大模块 |
| **结构化** | 默认输出应为报告化结构，而非一句话结论 |
| **K线图表** | 必须内嵌 K线+MA+MACD+成交量三窗联动图表 |
| **数据验证** | K线数据格式校验必需字段（Date, Open, Close, High, Low, Volume） |
| **HTML 安全** | 资讯与风险片段必须经过白名单清洗 |
| **双通道输出** | 默认同时生成 HTML 报告文件，并在 stdout 输出标准 JSON 元数据 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| ModuleNotFoundError: invest_core.* | 1. 确认已执行 `uv sync --extra all`<br>2. 使用仓库 uv 环境运行 | 改用 `uv run --project ~/projects/agent-skills python ...` |
| K线数据为空 | 1. 检查 JSON 文件是否存在<br>2. 验证文件格式 | 使用 `stock-historical-kline` 重新获取数据 |
| analysis_data 字段缺失 | 检查配置文件的 analysis_data | 配置文件需包含必需字段，或开启降级模式 |
| 模板加载失败 | 检查 templates/ 目录是否存在 | 使用 `--template` 指定正确路径 |

---

## 核心价值

- **一键生成**：无需逐一收集数据，一次调用生成完整机构级报告。
- **多维度覆盖**：公司概况、基本面、财务透视、竞对分析、技术面、消息面、风险评估。
- **可视化呈现**：内嵌 ECharts 三窗联动 K线图表（K线+成交量+MACD）。
- **持仓优化**：可选结合持仓数据，给出裁撤/加码指令。
- **降级保护**：数据不完整时自动切换为降级模式，确保报告生成。

---

## 触发规则

### 与其他技能的触发边界

| 用户意图 | 应触发技能 | 说明 |
|---------|-----------|------|
| 看单票实时价格、涨跌、最新报价 | `stock-realtime-quote` | 这是轻量查询，不需要生成长报告 |
| 看历史 K 线原始数据或导出 JSON | `stock-historical-kline` | 这是数据获取，不是研究报告 |
| 看技术指标体检、趋势评分、九剑诊断 | `stock-health-check` | 这是技术面诊断，不是完整投研 |
| 看持仓盈亏、账户表现、分市场对账 | `stock-portfolio-ledger` | 这是结果查询，不是个股研究 |
| 看今日复盘、指数情绪、板块热力、涨跌原因 | `stock-daily-review` | 这是盘后分析，不是单票深度报告 |
| 看单只股票的完整研究报告 | `stock-deep-dive-report` | 这是本技能的标准触发场景 |

### 组合请求的处理顺序

- "**先看实时表现，再给完整报告**" → `stock-realtime-quote` → `stock-deep-dive-report`
- "**先做技术体检，再给完整报告**" → `stock-health-check` → `stock-deep-dive-report`
- "**先看持仓结果，再挑一只个股做深度分析**" → `stock-portfolio-ledger` → `stock-deep-dive-report`

---

## 调用示例

### 方式一：使用配置文件生成报告
```bash
uv run python skills/stock-deep-dive-report/scripts/generate_report.py skills/stock-deep-dive-report/scripts/config_example.json
```

默认输出包含两部分：

1. HTML 报告文件，写入 `output_path`
2. `## JSON` 标记后的标准 JSON 元数据，适合下游脚本或 Agent 复用

### 方式二：指定输出路径
```bash
uv run python skills/stock-deep-dive-report/scripts/generate_report.py config.json --output ./my_report.html
```

### 方式三：只输出标准 JSON 元数据
```bash
uv run python skills/stock-deep-dive-report/scripts/generate_report.py config.json --json-only
```

### 方式四：只输出 HTML 报告生成结果
```bash
uv run python skills/stock-deep-dive-report/scripts/generate_report.py config.json --html-only
```

### 方式五：使用完整工作流（推荐）
```bash
uv run python skills/stock-deep-dive-report/scripts/workflow_example.py 600519 贵州茅台
```

---

## 报告标准结构

| 模块 | 内容 | 数据来源 |
|------|------|---------|
| **公司概况与商业模式** | 核心竞争力、股权结构、产业链定位 | LLM 填充 |
| **视觉财务透视** | F10 核心指标（PE/PB/ROE/现金流等） | LLM + 数据源 |
| **基本面深度分析** | 5年财务趋势、估值百分位 | LLM 填充 |
| **竞对雷达** | 细分赛道竞争对手扫描、行业排位 | LLM 填充 |
| **K线图可视化** | 三窗联动：K线、成交量、MACD | `invest_core.kline_service` |
| **技术面深度分析** | 趋势判断、量价关系、支撑阻力 | `invest_core.indicators.*` |
| **消息面与舆情** | 最新公告、机构评级、研报去水 | LLM + web_search |
| **风险因素** | Top 5 风险点及概率 | LLM 填充 |
| **投资建议** | 买入/持有/卖出、目标价、止损位 | LLM 填充 |
| **持仓优化建议** | 裁撤/加码指令（可选，需持仓数据） | LLM + portfolio.json |

---

## 研报去水算法

报告应遵循以下原则，剔除机构吹捧词汇：

| 应剔除的词汇 | 替换方向 |
|-------------|---------|
| "业绩有望大幅增长" | 量化增长率区间 |
| "估值具有安全边际" | 给出具体 PE/PB 百分位 |
| "给予强烈推荐评级" | 给出目标价和上涨空间 |
| "长期看好" | 给出时间周期和触发条件 |

---

## 配置文件格式

```json
{
  "symbol": "600519",
  "name": "贵州茅台",
  "kline_json_path": "./kline_data.json",
  "template_path": "./templates/report_template_v2.html",
  "output_path": "./report_600519.html",
  "analysis_data": {
    "business_model": "高端白酒酿造与销售",
    "competitive_advantage": "品牌壁垒、定价权",
    "pe_ttm": "28.5",
    "pb_ratio": "12.3",
    "roe_5y": "35%",
    "financial_analysis": "...",
    "technical_analysis": "...",
    "news_items": ["公告1", "公告2"],
    "risks": ["风险1", "风险2"],
    "recommendation": "买入",
    "target_price": "2200",
    "stop_loss": "1600",
    "fundamental_diagnosis": {
      "score": -0.1,
      "rating": "平庸 (Average)",
      "is_exploded": false,
      "radar_scores": {
        "profitability": 1.0,
        "safety": 3.0,
        "growth": 2.5,
        "valuation": 2.75,
        "efficiency": 3.0
      }
    },
    "technical_strategy": {
      "meta": {
        "symbol": "600519",
        "records": 120,
        "templates": ["strategy-520-pullback"]
      },
      "summary": {
        "decision": "buy",
        "matched_count": 1,
        "entry_range": [1780.0, 1820.0],
        "stop_loss_range": [1680.0, 1720.0],
        "target_range": [2100.0, 2200.0],
        "risk_reward": 2.1
      },
      "matches": [
        {
          "template": "strategy-520-pullback",
          "matched": true,
          "bias": "buy",
          "reason": "MA5上穿并站稳MA20，最新收盘价在回踩MA5均线附近支撑位时受到有力支撑确认。"
        }
      ]
    }
  }
}
```

---

## 数据依赖

| 依赖 | 用途 | 说明 |
|------|------|------|
| `invest_core.kline_service` | 获取历史 K线数据 | packages/invest_core/src/invest_core/kline_service.py |
| `invest_core.data_utils.kline_loader` | 加载/校验 K线 JSON | packages/invest_core/src/invest_core/data_utils/kline_loader.py |
| `invest_core.indicators.*` | 技术指标计算 | MA/MACD/RSI/KDJ/BOLL 等 |
| LLM | 生成分析文本 | Agent 负责 |
| web_search | 获取消息面信息 | Agent 内置工具 |
| portfolio.json | 持仓优化建议 | 可选，~/.local/share/agent-skills/invest/portfolio.json |

---

## 稳定性保障

- ✅ **数据验证**：K线数据格式校验（必需字段、数值类型）
- ✅ **HTML 清洗**：对资讯与风险片段做白名单清洗，兼顾安全与结构化渲染
- ✅ **降级模式**：K线缺失或图表资源加载失败时切换为文字版图表区域
- ✅ **严格校验**：`analysis_data` 缺必填字段时默认直接失败，可通过 `allow_incomplete_analysis: true` 开启降级输出

---

## 文件说明

```
stock-deep-dive-report/
├── SKILL.md                      # 技能文档
├── scripts/
│   ├── generate_report.py        # 报告生成器（核心）
│   ├── workflow_example.py       # 完整工作流示例
│   ├── config_example.json       # 配置示例
│   └── test_generate_report.py   # 测试脚本
└── templates/
    └── report_template_v2.html   # HTML 模板（含 ECharts）
```

---

## Output Contract

`generate_report.py` 现在支持三种输出模式：

1. 默认模式：生成 HTML 报告文件，并在 stdout 输出 JSON channel
2. `--json-only`：只输出标准 JSON 元数据
3. `--html-only`：只输出 HTML 报告成功信息，不输出 JSON

JSON payload 的核心结构如下：

```json
{
  "schema_version": "1.0",
  "meta": {
    "symbol": "600519",
    "name": "贵州茅台",
    "generated_at": "2026-05-26 20:00:00",
    "template_path": "/abs/path/to/report_template_v2.html"
  },
  "summary": {
    "kline_row_count": 250,
    "analysis_field_count": 11,
    "allow_incomplete_analysis": false,
    "validation_errors": []
  },
  "artifacts": {
    "html_report_path": "/abs/path/to/report_600519.html",
    "kline_json_path": "/abs/path/to/kline_600519.json"
  },
  "analysis": {
    "recommendation": "买入",
    "target_price": "2200",
    "stop_loss": "1600",
    "summary_logic": "长期看好，短期注意回调风险"
  }
}
```

如果下游需要稳定解析结果，优先使用 `--json-only`。

---

## Minimal Eval Suite

Use `references/minimal-eval-suite.md` as the regression source of truth for this skill.

Run the full minimal suite after changing `SKILL.md`, `scripts/generate_report.py`, or report templates:

```bash
uv run python skills/stock-deep-dive-report/scripts/run_deep_dive_report_eval.py
```

Run a preflight check before real report generation:

```bash
uv run python skills/stock-deep-dive-report/scripts/validate_deep_dive_report.py \
  --config skills/stock-deep-dive-report/scripts/config_example.json
```

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. K线数据不完整导致图表无法渲染
> - **坑位表现**：使用腾讯财经部分美股代码时，仅返回首日+最新日两条K线，导致图表显示异常。
> - **防范对策**：优先使用 A股或港股代码，或在配置中开启 `allow_incomplete_analysis: true` 降级模式。
>
> ### 2. analysis_data 必需字段缺失
> - **坑位表现**：配置文件缺少 business_model、risks 等必需字段时，报告生成会直接失败。
> - **防范对策**：确保配置文件包含所有必需字段，或显式设置 `allow_incomplete_analysis: true` 开启降级输出。
>
> ### 3. HTML 安全注入风险
> - **坑位表现**：用户输入的资讯内容可能包含恶意脚本，导致 XSS 攻击。
> - **防范对策**：脚本内置 SafeHTMLFragmentParser，仅允许白名单标签（div/p/span/ul/ol/li/strong/em），自动过滤 script/style 等危险标签。
>
> ### 4. 模板路径错误
> - **坑位表现**：相对路径模板文件找不到，导致报告生成失败。
> - **防范对策**：使用相对于项目根目录的完整路径。可通过 `--template` 参数显式指定模板路径。
