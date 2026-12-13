---
name: cdp-video-verification
description: >-
  Record desktop Electron/Chromium or web UI acceptance verification videos via CDP
  (Page.startScreencast + ffmpeg) with non-occluding top HUD step/expectation subtitles
  and optional Chinese TTS voiceover (edge-tts with macOS say fallback). Use whenever
  asked to record verification/demo videos, automate visual E2E proof videos, add
  step/expected-result HUD overlays, or dub verification recordings with Chinese TTS.
disable-model-invocation: true
---

# CDP Video Verification

Produce self-explanatory `.mp4` verification recordings (silent HUD annotations + optional Chinese TTS voiceover) with zero third-party npm dependencies on Node 22+.

## Prerequisites

- Running Chromium/Electron target with `--remote-debugging-port=<port>` (default `9333`).
- `ffmpeg` and `ffprobe` installed (resolved via `PATH`, `/opt/homebrew/bin`, or `/usr/local/bin`).
- Optional TTS: `uvx edge-tts` (default Chinese voice `zh-CN-XiaoxiaoNeural`) with automatic offline fallback to macOS `/usr/bin/say`.

## Core Workflow

### 1. Select the Right CDP Target

Query `http://127.0.0.1:<port>/json/list` via `getCdpTargets(port)` and pick the exact main `page` target URL rather than matching ambiguous substrings like `/chat` blindly (desktop apps often expose both a launcher shell and the active dev chat window).

### 2. Store All Temporary Files in Session Scratch

Keep temporary HTML fixtures, step audio `.mp3` clips, screencast `.jpg` frames, and `hud.ass` in a new, dedicated scratch directory (`workDir`). The recorder refuses an existing `workDir` and removes the directory it created after a successful recording when `cleanupWorkDir` is `true` (default).

### 3. Drive Interactions with Trusted CDP Events + Recorder Library

Import helpers from [cdp_video_recorder.mjs](./scripts/cdp_video_recorder.mjs) (pass the resolved path of this skill's `scripts/cdp_video_recorder.mjs` when running scripts):

```js
import {
  createCdpClient,
  getCdpTargets,
  recordAnnotatedScenario,
} from '<skill-dir>/scripts/cdp_video_recorder.mjs';
```

Define structured steps with `hudPath` (action path), `hudExpect` (expected/observed result using ASCII tags like `[PASS]` / `[ALL PASS]`—never emoji such as `✅` because `PingFang SC` lacks emoji glyphs in `libass`), and optional `tts` narration:

```js
const result = await recordAnnotatedScenario({
  cdp,
  banner: '【端到端验收】场景总览标题',
  outMp4Path: '<artifactDir>/verification-demo.mp4',
  workDir: '<artifactDir>/scratch/_rec_tmp',
  tts: { engine: 'auto', voice: 'zh-CN-XiaoxiaoNeural', audioBitrate: '64k' }, // use 'none' for silent HUD-only regression
  video: { crf: 23, maxWidth: 0 }, // set maxWidth: 1280 for smaller batch archive files
  steps: [
    {
      id: 'step1',
      tts: '场景一，打开页面并核对解析出的文档标题。',
      hudPath: 'Step 1/2 · 打开目标页面',
      hudExpect: '预期：显示初始状态 ｜ [PASS]',
      postHoldMs: 1200, // default 1200ms visual reading pause AFTER step.run finishes
      audioTailMs: 600, // default 600ms breathing pause AFTER TTS voiceover ends
      run: async ({ cdp, waitForCondition, setHud }) => {
        // Trigger real clicks/keys via cdp.clickPoint / cdp.typeText / cdp.pressKey
        // Dynamically update HUD with live observed values (or return { hudPath, hudExpect }):
        setHud({
          hudExpect: '实测：解析成功（耗时 420ms） ｜ [PASS]',
        });
      },
    },
  ],
});
```

### Narration & Pacing Best Practices

- **Balanced Narration Length (20–45 Chinese chars / ~4–8s per step)**: Keep `tts` concise and aligned with the step's actual interaction duration—avoid 14s+ walls of text on fast 1s actions, while leaving comfortable room for explanation.
- **Dual-Anchor Breathing Room (No Audio-Visual Rush)**: Each step automatically holds for:
  $$\text{targetStepMs} = \max\bigl(\text{minHoldMs (1500)},\; \text{runElapsed} + \text{postHoldMs (1200)},\; \text{audioDur} \times 1000 + \text{audioTailMs (600)}\bigr)$$
  - Even if `step.run` takes longer than the TTS audio (e.g. a 3s network delay with a 2.5s narration), `postHoldMs` (default `1200ms`) guarantees the final UI state stays visible on screen for at least 1.2s so viewers can read the result before transitioning.
  - When TTS is longer than `step.run`, `audioTailMs` (default `600ms`) adds a natural 0.6s silence after the voiceover finishes so steps never feel rushed.

Key behaviors built into `recordAnnotatedScenario`:
- Connects and verifies `Page.enable` / `Page.bringToFront` first, then synthesizes all step TTS audio clips **in parallel** (`Promise.all` via async `execFile`).
- Sends `Page.screencastFrameAck` immediately inside the `Page.screencastFrame` listener while serializing frame writes through `frameWriteChain`, and injects step-boundary keyframes (`Page.captureScreenshot`) whenever the page has been static for `>250ms` so HUD step transitions never bleed across old frames.
- Supports dynamic HUD updates via `setHud({ hudPath, hudExpect })` (or returning `{ hudPath, hudExpect }` from `step.run`) so real observed metrics/titles collected during execution are burned into the step's ASS subtitle.
- Automatically captures `failure_<stepId>.png` inside `workDir` and preserves `workDir` if any `step.run` throws an assertion/timeout error.
- Uses `ffmpeg -f concat` with real timestamps so static pauses are preserved accurately instead of fast-forwarded.
- Pads a `184px` `#14171f` HUD header above the captured viewport so subtitles never obscure the tested UI.

### 4. Verify the Output Video

Inspect the generated `.mp4` with an available video viewer or representative extracted frames after encoding to verify HUD alignment, legibility, and expected visual transitions.

## When to Switch to macOS `screencapture`

Read [screencapture-fallback.md](./references/screencapture-fallback.md) only if the scenario must capture OS-native dialogs (file pickers) or system IME candidate popups outside Chromium's compositor.
