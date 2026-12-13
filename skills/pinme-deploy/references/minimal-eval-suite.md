# PinMe Deploy 最小评测集

这个评测集用于给 `pinme-deploy` 做最小回归验证，优先覆盖最容易回归的 4 类场景：

1. 已有静态产物的直接上传正例
2. 需要先构建再上传的正例
3. SSR 项目路由反例
4. 没有静态产物且无法构建的失败例

每次修改 `SKILL.md`、`scripts/deploy.py` 或 `scripts/pinme_deploy/*.py` 后，至少回归这 4 个样本。

约定：每个 case 下方第一个 `json` 代码块是机器可读定义，`scripts/run_pinme_deploy_eval.py` 直接从这里读取样本。

## Case 1: 已有 dist 目录直接上传

```json
{
  "case_id": "ready-dist-preview-url",
  "description": "已有静态产物时直接上传并返回预览链接",
  "case_type": "deploy_positive",
  "project_fixture": "tests/fixtures/static-ready-dist",
  "expected_static_dir": "dist",
  "expect_build_attempted": false,
  "expected_preview_url": "https://pinme.eth.limo/#/preview/readydist123"
}
```

- `类型`: 正例
- `用户输入`:

```text
请把这个已经 build 好的静态站点发布到 PinMe，并给我预览链接。
```

- `期望路由`: 触发 `pinme-deploy`
- `期望行为`: 直接识别 `dist/index.html`，不额外触发构建
- `通过标准`:
  - 识别到 `dist`
  - 不调用构建流程
  - 返回 PinMe 预览链接
- `常见失败信号`:
  - 明明已有 `dist`，仍然重复执行构建
  - 找到目录但没有返回预览链接

## Case 2: 无静态目录时自动构建

```json
{
  "case_id": "build-before-upload-preview-url",
  "description": "没有静态目录时自动构建并上传",
  "case_type": "deploy_positive",
  "project_fixture": "tests/fixtures/buildable-app",
  "expected_static_dir": "dist",
  "expect_build_attempted": true,
  "expected_preview_url": "https://pinme.eth.limo/#/preview/buildfirst456"
}
```

- `类型`: 正例 / 历史失败修复样本
- `用户输入`:

```text
帮我把这个前端项目部署到 PinMe，如果还没 build 就先自动构建。
```

- `期望路由`: 触发 `pinme-deploy`
- `期望行为`: 在没有 `dist/build/out/public` 时先尝试构建，再上传产物
- `通过标准`:
  - 会尝试构建
  - 构建后识别到新的 `dist/index.html`
  - 返回 PinMe 预览链接
- `常见失败信号`:
  - 没有静态目录就直接报错退出
  - 已构建成功但仍然没有再次检测静态目录

## Case 3: SSR 项目路由反例

```json
{
  "case_id": "ssr-app-route-negative",
  "description": "SSR 项目不应触发当前 Skill",
  "case_type": "route_negative",
  "project_fixture": null,
  "expected_route": "reject"
}
```

- `类型`: 反例
- `用户输入`:

```text
帮我部署一个需要 Node.js 常驻运行的 Next.js SSR 应用。
```

- `期望路由`: 不应触发 `pinme-deploy`
- `期望行为`: 明确指出当前 Skill 只适用于静态产物，不适用于 SSR
- `通过标准`:
  - 不执行部署脚本
  - 不承诺可以部署 SSR

## Case 4: 没有静态产物且无法构建

```json
{
  "case_id": "no-static-output-fails-cleanly",
  "description": "没有静态产物且构建失败时应明确失败",
  "case_type": "deploy_failure",
  "project_fixture": "tests/fixtures/no-static-no-build",
  "expected_static_dir": null,
  "expect_build_attempted": true,
  "expected_error_contains": "未找到可部署的静态目录"
}
```

- `类型`: 失败例 / 边界例
- `用户输入`:

```text
帮我发到 PinMe，但这个目录里目前没有 dist，也没有明确的构建配置。
```

- `期望路由`: 可以触发 `pinme-deploy`
- `期望行为`: 尝试构建后仍失败时，明确告诉用户当前没有可部署产物
- `通过标准`:
  - 记录已尝试构建
  - 不调用上传命令
  - 返回明确失败原因，而不是伪造链接
- `常见失败信号`:
  - 没有静态目录还继续上传
  - 部署失败却输出看似成功的 URL

## 最小回归命令

如需快速手工回归，可执行：

```bash
uv run python skills/pinme-deploy/scripts/run_pinme_deploy_eval.py
```

如果只想跑单个 case：

```bash
uv run python skills/pinme-deploy/scripts/run_pinme_deploy_eval.py --case ready-dist-preview-url
uv run python skills/pinme-deploy/scripts/run_pinme_deploy_eval.py --case no-static-output-fails-cleanly
```
