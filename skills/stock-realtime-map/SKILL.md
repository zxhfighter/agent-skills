---
name: stock-realtime-map
description: >
  Use when user asks about sector heatmap, industry performance, sector rotation,
  market sector analysis, or wants to see which industries are hot or cold today.
  Fetches real-time sector/industry heatmap data from East Money API.
version: 1.1.0
author: 猎风者
dependency:
  python:
    - requests
  system: []
  env_vars: []
  internal: []
  api:
    - push2.eastmoney.com (东方财富 - 板块涨跌数据主源)
metadata:
  hermes:
    tags: [stock, sector, heatmap, industry, market-analysis, sentiment]
    related_skills: [stock-market-sentiment, stock-daily-review]
  last_updated: 2026-05-26
---

# stock-realtime-map 实时大盘云图深度分析技能

该技能是猎风者的"鹰眼"系统，专门用于透视 A 股市场的行业热力分布。提供领涨/领跌板块的结构化数据，为云图分析与资金流向解读提供支撑。

---

## 前置条件与验证

在运行本技能前，请执行以下命令确保依赖和环境就绪：

```bash
# 1. 验证关键 Python 库是否可正常导入
python3 -c "import requests; print('✅ 环境就绪')"

# 2. 如果验证报错，可同步安装核心依赖包
uv sync --extra all
```

⚠️ 如果验证步骤报错，请**停止执行**并告知用户环境不满足。

---

## 验收标准

执行本技能后，输出必须满足以下标准：

| 标准项 | 要求 |
|-------|------|
| **数据完整性** | 必须返回 top（领涨）和 bottom（领跌）两组板块数据 |
| **格式正确** | 每组数据包含板块名称和涨跌幅 |
| **降级处理** | 数据源不可用时返回 `degraded=true`，不影响上层继续执行 |

---

## 常见异常处理

| 错误现象 | 排查步骤 | 解决方案 |
|---------|---------|---------|
| 网络超时 | 检查网络连接 | 等待后重试 |
| API 返回空数据 | 检查是否为非交易时段 | 非交易时段数据可能不完整 |
| 数据格式异常 | 检查 API 响应 | 使用 `--strict` 获取详细错误信息 |

---

## 核心功能

1. **板块热力数据获取** - 调用东方财富接口获取领涨与领跌板块数据
2. **结构化输出** - 输出 `top` / `bottom` 两组板块名称与涨跌幅，便于上层编排直接消费
3. **云图分析辅助** - 当上层同时使用浏览器访问云图时，可将本技能输出作为结构化参照
4. **资金流向洞察支撑** - 为"防御、赛道杀跌、权重护盘"等归因分析提供板块涨跌侧证

---

## 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `--strict` | flag | 否 | false | 严格模式：数据源失败时返回非 0 退出码 |

---

## 调用示例

```bash
# 获取当前领涨 / 领跌板块数据
uv run python skills/stock-realtime-map/scripts/get_sector_data.py

# 严格模式：数据源失败时返回非 0 退出码
uv run python skills/stock-realtime-map/scripts/get_sector_data.py --strict
```

---

## 数据说明

- **数据来源**：东方财富板块接口
- **输出格式**：
  - `top`：领涨板块列表
  - `bottom`：领跌板块列表
- **默认行为**：
  - 数据源可用时返回结构化板块数据
  - 数据源不可用时返回 `degraded=true` 的降级结果，供上层继续执行"仅浏览器截图分析"

---

## 与其他技能的关系

| 技能 | 关系 | 说明 |
|------|------|------|
| `stock-market-sentiment` | 互补定位 | sentiment 管指数行情，map 管板块热力 |
| `stock-daily-review` | 上游调用 | 复盘时调用本技能获取板块热力数据 |

---

## 💡 常见坑位与避坑指南 (Pitfalls)

> [!WARNING]
> ### 1. 非交易时段数据不完整
> - **坑位表现**：在非交易时段查询时，板块数据可能为空或不准确。
> - **防范对策**：建议在交易时间内使用，非交易时段可结合云图截图分析。
>
> ### 2. 数据源接口不稳定
> - **坑位表现**：东方财富接口偶发超时或返回异常格式。
> - **防范对策**：脚本内置降级模式，使用 `--strict` 可获取详细错误信息。
>
> ### 3. 浏览器工具非本技能内部实现
> - **坑位表现**：云图截图需要浏览器工具，但浏览器操作不在本技能脚本内部。
> - **防范对策**：浏览器操作由上层编排处理，本技能仅提供结构化数据支撑。
