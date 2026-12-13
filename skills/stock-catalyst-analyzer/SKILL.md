---
name: stock-catalyst-analyzer
description: >
  Use when the user asks for stock news analysis, catalyst de-watering, corporate events
  relevance, M&A/M&A rumors, shareholdings changes, industry conferences, or regulatory warning audits.
  Generates de-watered facts and structured catalogs with impact levels.
version: 1.0.0
author: 猎风者
dependency:
  python:
    - pandas>=2.0.0
    - playwright>=1.40.0
    - cloudscraper>=1.2.71
  system: []
  env_vars: []
  internal:
    - invest_core.data_utils.symbol
metadata:
  hermes:
    tags: [stock, news, catalyst, de-water, research, corporate-events]
    related_skills: [stock-deep-dive-report, stock-health-check, stock-daily-review]
  last_updated: 2026-05-27
disable-model-invocation: true
---

# stock-catalyst-analyzer 消息面拼图与个股催化剂去水诊断引擎

该技能通过财经接口、爬虫与浏览器自动化，检索收集 A股/港股/美股个股在最近 7-30 天内的重大公告、行业事件与舆情新闻，过滤垃圾噪音后利用大模型进行“高保真去水”智能会诊，解析出纯净、量化、分级并具时效爆发力的实战重大催化剂拼图。

---

## 🛠️ 前置条件与验证

运行本技能前，请执行以下命令验证环境就绪：

```bash
# 验证核心爬虫依赖
uv run python -c "import cloudscraper; import playwright; print('✅ 核心爬虫依赖就绪')"

# 运行 preflight 环境校验
uv run python skills/stock-catalyst-analyzer/scripts/validate_catalyst_analyzer.py
```

---

## 验收标准

| 标准项 | 要求 |
|-------|------|
| **噪音过滤** | 必须过滤大盘常规分析、每日市值提醒等非单一企业特异性的常规垃圾新闻 |
| **纯度Facts** | 解析结果中必须剥离所有的机构吹捧溢美之词，翻译成可量化、高密度的数字事实证据 |
| **打标完整度** | 每个催化事件必须具备：类型 (Type)、时效周期 (Timeline)、影响评级 (Impact)、事实去水精粹 |
| **双通道输出** | 稳定支持 stdout 打印 `## JSON` 通道以及直接生成极客感高对比度的 HTML 渲染片断 |

---

## 配置文件与调用规约

### 1. 配置文件格式

```json
{
  "symbol": "002050",
  "name": "三花智控",
  "market": "CN",
  "period_days": 30,
  "output_path": "./catalyst_report.html",
  "allow_incomplete": true
}
```

### 2. Output Contract (JSON 契约)

```json
{
  "meta": {
    "symbol": "002050",
    "name": "三花智控",
    "analyzed_at": "2026-05-27 23:25:00",
    "period_days": 30
  },
  "summary": {
    "total_raw_fetched": 45,
    "valid_catalysts_count": 3,
    "sentiment_bias": "Positive"
  },
  "catalysts": [
    {
      "event_id": "cat-001",
      "title": "墨西哥热管理零部件生产基地建设加快",
      "category": "Tech",
      "impact_level": "High-Positive",
      "timeline": "Medium-Term",
      "raw_text": "公司拟加大在墨西哥热管理基地研发，有行业专家指出此举填补技术空白，业绩有望实现爆发式腾飞...",
      "dewatered_fact": "公司投资数亿元加速墨西哥基地建设，目前厂房已封顶，计划于 2026 年 Q3 正式量产，首期达产后将为北美新能源车企新增年产 50 万套热管理系统配套能力。"
    }
  ]
}
```

---

## 💡 常见坑位与防范 (Pitfalls)

> [!WARNING]
> ### 1. 反爬盾拦截或 IP 限制
> - **坑位表现**：财经网站对短时间内密集请求封锁，导致 API 返回 403。
> - **对策**：脚本内置 User-Agent 随机轮询、cloudscraper 会话维持，并在强拦截页面自动调度 Playwright 浏览器以真实无头浏览器模式防盾。
>
> ### 2. LLM 分析泛化产生水分复归
> - **坑位表现**：LLM 提炼总结时依旧喜欢沿用机构的新闻废话。
> - **对策**：System Prompt 中严厉限制禁用吹捧词（如“腾飞”、“绝佳”、“划时代”），一旦出现无具体数字事实支撑的赞美词，则自动视作过滤失败或进行二次清洗。
