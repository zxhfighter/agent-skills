# 06 - 前端工程与 UI/UX 设计系统类技能核心原理剖析

本分类共包含 **37 个技能**（全数位于 `workspace-coder/skills/`，其中 16 个为核心前端框架与设计系统技能，20 个为 **Impeccable UI 精修套件**，另加 `banner-design` 归入核心设计簇）。

---

## 一、 前端与设计系统架构图

```mermaid
flowchart TB
    Init["项目初始化: teach-impeccable<br/>扫描代码库 + UX访谈 -> 写入 .impeccable.md / CLAUDE.md"] --> Prep["强制前置: frontend-design<br/>确立审美方向 + AI Slop 自检"]

    subgraph Engines ["数据与 Token 驱动引擎 (含可执行脚本)"]
        BM25["ui-ux-pro-max<br/>BM25 检索引擎 (30+ CSV: 50风格/161色板/57字体)<br/>-> 生成 MASTER.md"]
        Tokens["design-system & brand<br/>3层 Token (Primitive->Semantic->Component)<br/>CSS变量生成/校验/品牌同步 (.cjs/.py)"]
        Gen["design & ui-styling<br/>Gemini AI Logo/Icon/CIP 生成<br/>shadcn_add.py + tailwind_config_gen.py"]
    end

    subgraph Rules ["框架性能与工程规范库 (Vercel 等)"]
        React["react-best-practices (70+ 规则) / composition-patterns<br/>react-native-skills (36+ 规则) / react-view-transitions<br/>web-design-guidelines / shadcn / emil-design-eng"]
    end

    subgraph Impeccable ["Impeccable 20 步 UI 精修闭环 (纯协议)"]
        Audit["诊断: audit (P0-P3) / critique (启发式打分)"]
        Fix["定向精修: adapt / arrange / animate / bolder / quieter / clarify<br/>colorize / delight / distill / extract / harden / normalize<br/>onboard / optimize / overdrive / polish / typeset"]
        Audit --> Fix
    end

    Prep --> Engines & Rules --> Impeccable
```

---

## 二、 簇 A：核心前端框架、工程规范与 Token 引擎（16 个，其中 5 个含可执行脚本）

### 1. 脚本驱动的设计数据与生成引擎（5 个）

1. **`ui-ux-pro-max`**（`workspace-coder/skills/ui-ux-pro-max`）
   - **核心原理**：内置纯 Python **BM25 文本检索引擎**（`scripts/core.py`, `search.py`）与 30+ 份结构化 CSV 数据集（覆盖 50+ 视觉风格、161 套配色、57 组字体配对、161 种产品类型、99 条 UX 准则与 10 大技术栈）。`scripts/design_system.py` 根据产品描述多维检索并合成项目级 `MASTER.md` 及页面级覆盖规则。
   - **入口**：`uv run python scripts/search.py ...`、`scripts/design_system.py`。

2. **`design-system`**（`workspace-coder/skills/design-system`）
   - **核心原理**：实现“原语（Primitive）→ 语义（Semantic）→ 组件（Component）”三层 Design Token 架构。Node 脚本（`scripts/{generate,validate,embed}-tokens.cjs`）负责编译与校验 CSS 变量；Python 脚本（`scripts/{generate-slide,search-slides,slide-token-validator,html-token-validator}.py`）负责战略级 HTML 幻灯片生成与 Token 合规性校验。

3. **`brand`**（`workspace-coder/skills/brand`）
   - **核心原理**：管理品牌声调与视觉资产，提供 `scripts/{extract-colors,inject-brand-context,sync-brand-to-tokens,validate-asset}.cjs`，可将 `brand-guidelines.md` 自动同步为设计系统 Token。

4. **`design`**（`workspace-coder/skills/design`）
   - **核心原理**：视觉资产路由与生成器，内置 `scripts/logo/*.py`、`scripts/icon/generate.py`、`scripts/cip/*.py`（调用 Gemini AI 生成 Logo、图标与企业 VI 识别系统）。

5. **`ui-styling`**（`workspace-coder/skills/ui-styling`）
   - **核心原理**：结合 shadcn/ui 与 Tailwind CSS 的工具化技能，提供 `scripts/shadcn_add.py` 与 `scripts/tailwind_config_gen.py`（含 `tests/` 与 97 个字体/画布资产）。

### 2. 框架性能、交互工程与指南规范（11 个，纯协议 + 规则库）

| 技能名称 | 核心底层原理与规则库规模 |
| :--- | :--- |
| `frontend-design` | 确立独特美学方向，内含 7 份 `reference/*.md` 指南与“AI Slop Test（反模板化自检）”，被 Impeccable 全系作为前置依赖调用 |
| `frontend-ui-engineering` | 生产级组件架构、状态管理、WCAG 2.1 AA 无障碍与响应式工程规范 |
| `emil-design-eng` | 679 行深度指南：Emil Kowalski 交互抛光哲学、动画决策树、弹簧物理（Spring Physics）与 GPU 合成层变换 |
| `react-best-practices` | Vercel 官方 70+ 条 `rules/*.md` 优先级规则库（消除请求瀑布流、Bundle 瘦身、RSC 边界、重渲染控制） |
| `composition-patterns` | Vercel 8 条 `rules/*.md`：复合组件模式、消除布尔属性爆炸、React 19 免 `forwardRef` 范式 |
| `react-native-skills` | Vercel 36+ 条 `rules/*.md`：Expo/RN 列表虚拟化、Reanimated GPU 动画属性与内存优化 |
| `react-view-transitions` | Vercel 4 份参考指南：`<ViewTransition>`、`addTransitionType`、CSS 伪元素编排与 Next.js 集成方案 |
| `web-design-guidelines` | 对照 Vercel Web Interface Guidelines 对前端代码执行合规审计 |
| `shadcn` | 约束 `allowed-tools` 为 `shadcn@latest` CLI 与 MCP，配合 `cli.md`/`mcp.md`/`customization.md` 规范组件安装与定制 |
| `banner-design` | 结合 `references/banner-sizes-and-styles.md` 规范各平台 Banner 尺寸与视觉层级 |
| *(注：`slides` 已在 02 报告中归类剖析)* | — |

---

## 三、 簇 B：Impeccable UI/UX 精修套件（20 个，全数 `user-invocable: true`）

这是一套高度协同的 **UI 诊断与微创精修协议族**。其核心运行机制为：
1. **持久化上下文**：由 `teach-impeccable` 扫描项目代码并访谈用户后，将 `## Design Context` 写入 `.impeccable.md`（及 `CLAUDE.md`）。
2. **强制前置（MANDATORY PREPARATION）**：其余 19 个技能在动任何代码前，必须先检查 Design Context 并加载 `/frontend-design` 建立审美基线，确保精修不偏离整体品牌调性。

| 分类 | 技能名称 | 核心精修维度与工作原理 |
| :--- | :--- | :--- |
| **初始化** | `teach-impeccable` | 一次性代码库扫描 + UX 访谈 → 持久化生成 `.impeccable.md` |
| **诊断评估** | `audit`<br>`critique` | `audit` 扫描无障碍/性能/主题/响应式/反模式输出 **P0–P3 分级报告**；<br>`critique` 依据 `references/{cognitive-load,heuristics-scoring,personas}.md` 进行定量启发式打分与认知负荷评估 |
| **布局与排版** | `adapt`<br>`arrange`<br>`typeset` | `adapt` 适配多端断点与触控热区；`arrange` 修复栅格对齐、间距尺度与视觉节奏；`typeset` 优化字体配对、字号阶梯与 45–75ch 行宽 |
| **视觉强度调节** | `bolder`<br>`quieter`<br>`colorize`<br>`distill` | `bolder` 增强平庸界面的视觉张力；`quieter` 给过度喧宾夺主的界面降噪；`colorize` 为单调灰白界面注入策略性色彩；`distill` 剔除冗余复杂度回归本质 |
| **动效与情感化** | `animate`<br>`delight`<br>`overdrive` | `animate` 注入有目的性的微交互与过渡；`delight` 设计令人印象深刻的彩蛋与情绪峰值；`overdrive` 实现 Shader、物理弹簧、滚动驱动等 60fps 高阶特效 |
| **文案与引导** | `clarify`<br>`onboard` | `clarify` 优化按钮文案、微文案与报错提示；`onboard` 重塑空状态（Empty State）与首屏引导转化链路 |
| **工程收口与系统化** | `extract`<br>`normalize`<br>`harden`<br>`optimize`<br>`polish` | `extract` 沉淀重复组件与 Token 至设计系统；`normalize` 将漂移样式拉回 Token 规范；`harden` 加固 i18n/超长文本溢出/异常兜底；`optimize` 优化渲染/图片/Bundle 性能；`polish` 上线前终审 8 种交互状态（hover/focus/disabled/loading 等）与像素级对齐 |
