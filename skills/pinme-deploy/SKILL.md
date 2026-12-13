---
name: pinme-deploy
description: >
  Use when the user wants to deploy a static frontend project to PinMe/IPFS,
  generate a shareable preview URL, or upload an existing `dist`/`build`/`out`/`public`
  directory. Works for static exports from React, Vue, Vite, Angular, and Next.js static export.
  Do not use for SSR apps, backend services, or requests that only ask how PinMe works without deploying.
disable-model-invocation: true
---

# Deploying To PinMe

Deploy a static frontend project to PinMe with the existing Python wrapper in this skill.
Prefer the script over manual CLI assembly because it already validates the project path,
checks Node.js, ensures the `pinme` CLI exists, detects the static directory, and extracts the preview URL.

## Use This Skill When

- Deploy a static site or SPA to PinMe/IPFS.
- Generate a preview URL for a frontend build.
- Upload a ready-made static directory such as `dist`, `build`, `out`, or `public`.
- Deploy a project that may need one build step before upload.

## Do Not Use This Skill When

- The project is a server-rendered app that requires a running Node.js server.
- The project has no static export output and no clear build path.
- The user only wants conceptual help about PinMe, IPFS, routing, or deployment strategy.
- The user needs custom domain binding or advanced PinMe account management not covered by `scripts/deploy.py`.

## Inputs

Input:

- `project_path: string`
  - Absolute or relative path to the frontend project directory.
  - Default: current working directory.
- `pinme_config?: object`
  - Optional project config loaded from `.pinme.json`, `pinme.json`, or `.pinme.config.json`.
- `env?: object`
  - Optional environment variables:
  - `PINME_APP_KEY`
  - `PINME_BUILD_COMMAND`
  - `PINME_STATIC_DIR`
  - `PINME_VERBOSE`

Output:

- `success: boolean`
- `preview_url?: string`
- `deployed_dir?: string`
- `build_attempted: boolean`
- `error_message?: string`
- `next_action?: string`

## Preflight Checks

Before running deployment, verify all of the following:

- Confirm the target is a static frontend project or a static export directory.
- Confirm the directory exists, is a real directory, and is writable.
- Confirm Node.js is available and version major is at least `16`.
- Expect the script to install `pinme` globally with `npm install -g pinme` when missing.
- Check whether the project already contains one of these deployable directories with `index.html`:
  - `dist`
  - `build`
  - `out`
  - `public`
- If none exists, expect the script to look for a build command in config or `package.json`.

## Default Workflow

Follow this order. Do not skip validation steps.

- Step 1 - Identify the target project.
  - Use the user-provided path when available.
  - If no path is provided, use the current directory.
- Step 2 - Validate suitability.
  - Stop if the project is not a static frontend deployment target.
  - Stop if the path does not exist, is not a directory, is a symlink, or is not writable.
- Step 3 - Run the deployment wrapper.
  - From `skills/pinme-deploy/`, run:

```bash
uv run python scripts/deploy.py <project_path>
```

- Step 4 - Let the script handle the default path.
  - Check Node.js.
  - Ensure the `pinme` CLI exists.
  - Load config and environment overrides.
  - Detect `dist`, `build`, `out`, or `public`.
  - Attempt a build only when no deployable static directory is found.
  - Upload the detected directory with `pinme upload <dir> --yes`.
- Step 5 - Return the result.
  - If the script prints a preview URL, return it directly.
  - If no URL is found, report failure and include the next concrete troubleshooting step.

## Configuration Resolution

Use this precedence order:

1. Environment variables
2. Project config file:
   - `.pinme.json`
   - `pinme.json`
   - `.pinme.config.json`
3. Script defaults

Use these config keys only because they are what the script supports:

- `build_command`
- `static_dir`
- `app_key`
- `timeout`
- `verbose`

## Build And Directory Rules

- Use the configured `static_dir` when present.
- Otherwise detect the first existing directory in this priority order:
  - `dist`
  - `build`
  - `out`
  - `public`
- Only treat a directory as deployable when it contains `index.html`.
- If no static directory exists, attempt a build:
  - Use `build_command` from config when provided.
  - Otherwise inspect `package.json` and run the first supported build command:
    - `npm run build`
    - `yarn build`
    - `pnpm build`
- If the build fails or still produces no valid static directory, stop and report the failure.

## Result Contract

On success, report:

- `success: true`
- `preview_url: <pinme preview url>`
- `deployed_dir: <dist|build|out|public|configured dir>`
- `build_attempted: true|false`

On failure, report:

- `success: false`
- `error_message: <plain-language reason>`
- `next_action: <one concrete recovery step>`

Do not claim deployment succeeded unless the script output includes a URL.

## On Failure

- Path validation fails:
  - Stop immediately.
  - Tell the user the path is missing, invalid, symlinked, or not writable.
- Node.js check fails:
  - Stop immediately.
  - Ask the user to install or upgrade Node.js to `>=16.13.0`.
- `pinme` installation fails:
  - Stop immediately.
  - Tell the user the global npm install likely needs permission or environment fixes.
- Static directory not found and build cannot run:
  - Stop immediately.
  - Ask the user to provide a build output directory or confirm the correct frontend project path.
- Build fails:
  - Return the build error summary.
  - Ask the user to fix the frontend build first.
- Upload succeeds but no preview URL is detected:
  - Treat the whole operation as failed.
  - Ask the user to inspect raw PinMe CLI output format or update the URL extraction rule.

Never invent a preview URL, deployment status, or uploaded directory.

## Pitfalls

- `History` router mode breaks on IPFS sub-routes.
  - Fix: use hash routing such as `/#/about` when previewing via PinMe.
- The project looks like a frontend app but has no static export.
  - Fix: stop and confirm whether the app supports static build output before deploying.
- The script can try `npm install -g pinme`, which may fail on restricted environments.
  - Fix: surface the permission issue and ask the user to install `pinme` manually or fix npm permissions.
- A `public/` directory may exist in source code but not be the final build artifact.
  - Fix: prefer an explicit `static_dir` config when the project layout is non-standard.
- A build can pass but still produce no `index.html` in the expected output directory.
  - Fix: report that deployment cannot continue until a real static output exists.

## Examples

Deploy the current project:

```bash
uv run python scripts/deploy.py
```

Deploy a specific project:

```bash
uv run python scripts/deploy.py /absolute/path/to/frontend-project
```

Use environment overrides:

```bash
PINME_APP_KEY="your-app-key" PINME_STATIC_DIR="dist" uv run python scripts/deploy.py /absolute/path/to/frontend-project
```

## Minimal Eval

Use the minimal regression suite in `references/minimal-eval-suite.md` after changing this Skill or its scripts.

Run the full suite:

```bash
uv run python skills/pinme-deploy/scripts/run_pinme_deploy_eval.py
```

Run a single case:

```bash
uv run python skills/pinme-deploy/scripts/run_pinme_deploy_eval.py --case ready-dist-preview-url
```

## Quick Validation Checklist

Before considering the task complete, confirm all of these:

- A real project path was used.
- The target is a static deployment target.
- The script ran without path or dependency errors.
- A deployable directory was found or produced by the build.
- The final answer includes either a real preview URL or a precise failure reason with one next step.
