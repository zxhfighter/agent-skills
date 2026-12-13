---
name: diagnosing-stock-fundamentals
description: >
  Use when user asks about comprehensive fundamental analysis, company health check,
  solvency safety, profitability, growth quality, valuation water level, or official financial reports for a stock.
  Executes a 5-dimension radar analysis (Profitability, Solvency, Growth, Valuation, Efficiency) and CNINFO compliance排雷.
version: 1.0.0
author: 猎风者
dependency:
  python:
    - pandas>=2.0.0
    - playwright>=1.40.0
    - yfinance>=0.2.0
    - curl_cffi>=0.6.0
    - jinja2>=3.0.0
    - rich>=13.0.0
  system:
    - playwright install chromium
  env_vars: []
  install_time: ~3分钟
metadata:
  hermes:
    tags: [stock, fundamental, diagnosis, financial-health, compliance, consensus, reports]
    related_skills: [stock-health-check, stock-deep-dive-report]
disable-model-invocation: true
---

# diagnosing-stock-fundamentals 机构级基本面智能诊断体检技能

该技能整合了 **Playwright 无头浏览器加载同花顺财务分析**、**yfinance 结构化指标拉取** 以及 **巨潮资讯网官方监管公告排雷**，为用户个股提供权威的五维财务体检及暴雷排排雷看板。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和浏览器组件就绪：

```bash
# 1. 运行技能级 preflight 校验脚本
uv run python skills/diagnosing-stock-fundamentals/scripts/validate_fundamental.py
```

⚠️ 如果验证步骤报错，请**停止执行**并根据错误信息安装对应依赖（例如：`uv add jinja2` 或 `uv run playwright install chromium`）。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **完整性** | 必须包含五维指标得分（盈利、债务、成长、估值、效率）以及巨潮官方立案排雷判定 |
| **一票否决** | 若最近12个月内巨潮有“立案调查”、“监管处罚”等公告，必须强制判定为“高危暴雷”级，且得分锁定为 -5.0 |
| **信披溯源** | 必须获取最新年度报告/季度报告的官方披露 PDF 链接 |
| **双通道输出** | 默认同时在控制台输出彩色 Rich Table 看板，并在目标目录输出科技暗黑主题的 HTML 看板 |

---

## 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `symbol` | string | 是 | - | 股票代码（如 `600519`, `AAPL`, `00700`） |
| `--market` | string | 否 | AUTO | 市场类型 (`CN`, `HK`, `US`, `AUTO`) |
| `--output-dir` | string | 否 | invest/ | HTML 可视化看板和截图的输出路径 |
| `--no-screenshot` | flag | 否 | false | 仅提取文本，不抓取网页局部截图（适合纯终端服务器） |
| `--json-only` | flag | 否 | false | 仅输出标准 JSON 诊断元数据，供程序消费 |

---

## 调用示例

### 方式一：对贵州茅台进行全方位基本面智能体检
```bash
uv run python skills/diagnosing-stock-fundamentals/scripts/run_fundamental_eval.py --symbol 600519 --market CN
```

### 方式二：对美股苹果公司 (AAPL) 进行财务诊断
```bash
uv run python skills/diagnosing-stock-fundamentals/scripts/run_fundamental_eval.py --symbol AAPL --market US
```

### 方式三：仅输出 JSON 格式的元数据供下游脚本处理
```bash
uv run python skills/diagnosing-stock-fundamentals/scripts/run_fundamental_eval.py --symbol 600519 --json-only
```

---

## IO Contract (输入输出契约)

### Output JSON Schema
当以 `--json-only` 执行时，输出符合以下数据格式合同：

```json
{
  "symbol": "600519",
  "name": "贵州茅台",
  "market": "CN",
  "score": 2.2,
  "rating": "👍 优秀 (Good)",
  "advice": "企业健康度良好，盈利稳定且负债合理...",
  "radar_scores": {
    "profitability": 4.8,
    "safety": 4.5,
    "growth": 3.0,
    "valuation": 2.1,
    "efficiency": 3.8
  },
  "reasons": [
    "🟢 盈利极佳：最新 ROE 为 30.5%，赚钱效率极强"
  ],
  "warnings": [],
  "is_exploded": false,
  "official_reports": [
    {
      "title": "贵州茅台2025年第一季度报告",
      "pub_date": "2025-04-20",
      "pdf_url": "http://static.cninfo.com.cn/finalpage/..."
    }
  ]
}
```

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. Playwright 浏览器驱动缺少系统依赖
> - **坑位表现**：在全新部署的 Docker 容器或 Headless 服务器中运行 Playwright 报错 `BrowserType.launch: Executable doesn't exist`。
> - **防范对策**：必须优先执行 `validate_fundamental.py` 前置验证。如果报错，在终端执行 `uv run playwright install chromium` 安装浏览器。
>
> ### 2. 巨潮资讯网检索拼音码变态限制
> - **坑位表现**：巨潮网官方 API 要求 `stock` 参数必须带有拼音缩写和市场后缀（例如：`600519,gssh0600519`），极易拼接错误导致 400。
> - **防范对策**：本技能采用了“降维打击”式的优化设计——保持 `stock` 字段留空，直接将股票代码传给 `searchkey` 发起模糊搜索，再在 Python 内存中根据 `secCode` 运行精确匹配过滤。稳定性达 100%。
>
> ### 3. 页面网络请求阻塞导致 Playwright 超时死锁
> - **坑位表现**：同花顺简易诊断页面包含海量广告统计探针，如果使用 `wait_until="networkidle"` 很容易因为探针未加载完而触发超时崩溃。
> - **防范对策**：一律将 Playwright 等待机制设置为 `wait_until="domcontentloaded"`，加载后强行等待 3-4 秒给 JS 核心数据计算让路，这能极速提升数据提取稳定性和效率。
