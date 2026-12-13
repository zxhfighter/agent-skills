import fs from 'node:fs';
import path from 'node:path';
import { execFile, execFileSync } from 'node:child_process';
import { promisify } from 'node:util';

const execFileAsync = promisify(execFile);

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function resolveBin(name, fallbacks = []) {
  for (const candidate of fallbacks) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }
  return name;
}

export async function getCdpTargets(port = 9333, host = '127.0.0.1') {
  const res = await fetch(`http://${host}:${port}/json/list`);
  if (!res.ok) {
    throw new Error(`CDP HTTP /json/list failed with status ${res.status}`);
  }
  return res.json();
}

export function createCdpClient(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    let nextId = 1;
    const pending = new Map();
    const listeners = new Map();

    const failAll = (reason) => {
      for (const { rej, timer } of pending.values()) {
        clearTimeout(timer);
        rej(new Error(reason));
      }
      pending.clear();
    };

    ws.addEventListener('open', () => {
      resolve({
        send(method, params = {}, timeoutMs = 15000) {
          const id = nextId++;
          return new Promise((res, rej) => {
            const timer = setTimeout(() => {
              pending.delete(id);
              rej(new Error(`CDP timeout on ${method}`));
            }, timeoutMs);
            pending.set(id, { res, rej, timer });
            ws.send(JSON.stringify({ id, method, params }));
          });
        },
        onEvent(method, handler) {
          if (!listeners.has(method)) {
            listeners.set(method, new Set());
          }
          listeners.get(method).add(handler);
          return () => listeners.get(method)?.delete(handler);
        },
        async evaluate(expression) {
          const result = await this.send('Runtime.evaluate', {
            expression,
            returnByValue: true,
            awaitPromise: true,
          });
          if (result.exceptionDetails) {
            throw new Error(JSON.stringify(result.exceptionDetails));
          }
          return result.result?.value;
        },
        async clickPoint(x, y) {
          await this.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
          await this.send('Input.dispatchMouseEvent', {
            type: 'mousePressed',
            x,
            y,
            button: 'left',
            clickCount: 1,
          });
          await this.send('Input.dispatchMouseEvent', {
            type: 'mouseReleased',
            x,
            y,
            button: 'left',
            clickCount: 1,
          });
        },
        async pressKey(key, code, keyCode, modifiers = 0) {
          await this.send('Input.dispatchKeyEvent', {
            type: 'keyDown',
            key,
            code,
            windowsVirtualKeyCode: keyCode,
            nativeVirtualKeyCode: keyCode,
            modifiers,
          });
          await this.send('Input.dispatchKeyEvent', {
            type: 'keyUp',
            key,
            code,
            windowsVirtualKeyCode: keyCode,
            nativeVirtualKeyCode: keyCode,
            modifiers,
          });
        },
        async typeText(text, charDelayMs = 45) {
          if (charDelayMs <= 0) {
            await this.send('Input.insertText', { text });
            return;
          }
          for (const ch of text) {
            await this.send('Input.insertText', { text: ch });
            await sleep(charDelayMs);
          }
        },
        close() {
          ws.close();
        },
      });
    });

    ws.addEventListener('message', (event) => {
      const msg = JSON.parse(String(event.data));
      if (msg.id && pending.has(msg.id)) {
        const { res, rej, timer } = pending.get(msg.id);
        clearTimeout(timer);
        pending.delete(msg.id);
        if (msg.error) {
          rej(new Error(JSON.stringify(msg.error)));
        } else {
          res(msg.result);
        }
      } else if (msg.method && listeners.has(msg.method)) {
        for (const fn of listeners.get(msg.method)) {
          Promise.resolve(fn(msg.params)).catch(() => {});
        }
      }
    });

    ws.addEventListener('close', () => failAll('CDP WebSocket closed'));
    ws.addEventListener('error', (err) => {
      failAll('CDP WebSocket error');
      reject(err);
    });
  });
}

export async function waitForCondition(fn, timeoutMs = 8000, intervalMs = 150) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const value = await fn();
    if (value) {
      return value;
    }
    await sleep(intervalMs);
  }
  throw new Error('Timeout waiting for condition');
}

async function getMediaDurationSecAsync(
  filePath,
  ffprobeBin = resolveBin('ffprobe', ['/opt/homebrew/bin/ffprobe', '/usr/local/bin/ffprobe']),
) {
  const { stdout } = await execFileAsync(
    ffprobeBin,
    [
      '-v',
      'error',
      '-show_entries',
      'format=duration',
      '-of',
      'default=noprint_wrappers=1:nokey=1',
      filePath,
    ],
    { encoding: 'utf8' },
  );
  return parseFloat(stdout.trim());
}

function toAssTime(sec) {
  const s = Math.max(0, sec);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const rem = s % 60;
  const whole = Math.floor(rem);
  const cs = Math.round((rem - whole) * 100);
  return `${h}:${String(m).padStart(2, '0')}:${String(whole).padStart(2, '0')}.${String(cs % 100).padStart(2, '0')}`;
}

function sanitizeAssText(text) {
  return String(text ?? '')
    .replace(/✅/g, '[PASS]')
    .replace(/❌/g, '[FAIL]')
    .replace(/⚠️?/g, '[WARN]')
    .replace(/\\/g, '\\\\')
    .replace(/\{/g, '\\{')
    .replace(/\}/g, '\\}');
}

export async function synthesizeStepTts(steps, workDir, options = {}) {
  const {
    engine = 'auto',
    voice = 'zh-CN-XiaoxiaoNeural',
    rate = '+18%',
    sayVoice = 'Tingting',
    ffprobeBin = resolveBin('ffprobe', ['/opt/homebrew/bin/ffprobe', '/usr/local/bin/ffprobe']),
  } = options;

  if (engine === 'none') {
    return steps.map((s) => ({ ...s, audioPath: null, audioDur: 0 }));
  }

  return Promise.all(
    steps.map(async (step, index) => {
      if (!step.tts) {
        return { ...step, audioPath: null, audioDur: 0 };
      }
      const id = step.id || `step${index + 1}`;
      const mp3Path = path.join(workDir, `${id}.mp3`);
      if (engine === 'auto' || engine === 'edge-tts') {
        try {
          await execFileAsync('uvx', [
            'edge-tts',
            '--voice',
            voice,
            '--rate',
            rate,
            '--text',
            step.tts,
            '--write-media',
            mp3Path,
          ]);
          return {
            ...step,
            audioPath: mp3Path,
            audioDur: await getMediaDurationSecAsync(mp3Path, ffprobeBin),
          };
        } catch (err) {
          if (engine === 'edge-tts') {
            throw err;
          }
        }
      }

      const aiffPath = path.join(workDir, `${id}.aiff`);
      await execFileAsync('/usr/bin/say', ['-v', sayVoice, '-o', aiffPath, step.tts]);
      return {
        ...step,
        audioPath: aiffPath,
        audioDur: await getMediaDurationSecAsync(aiffPath, ffprobeBin),
      };
    }),
  );
}

export async function recordAnnotatedScenario({
  cdp,
  banner,
  steps,
  outMp4Path,
  workDir = path.join(path.dirname(outMp4Path), `_cdp_rec_${Date.now()}`),
  tts = {},
  video = {},
  ffmpegBin = resolveBin('ffmpeg', ['/opt/homebrew/bin/ffmpeg', '/usr/local/bin/ffmpeg']),
  ffprobeBin = resolveBin('ffprobe', ['/opt/homebrew/bin/ffprobe', '/usr/local/bin/ffprobe']),
  cleanupWorkDir = true,
}) {
  fs.mkdirSync(path.dirname(outMp4Path), { recursive: true });
  if (fs.existsSync(workDir)) {
    throw new Error(`Recording workDir already exists: ${workDir}`);
  }
  fs.mkdirSync(workDir, { recursive: true });

  await cdp.send('Page.enable');
  await cdp.send('Page.bringToFront');

  const preparedSteps = await synthesizeStepTts(steps, workDir, {
    ...tts,
    ffprobeBin,
  });

  const frames = [];
  let frameWriteChain = Promise.resolve();
  let firstFrameTs = null;
  let firstFrameWallMs = null;
  let lastFrameWallMs = 0;

  const pushBase64Frame = (data, ts) => {
    const idx = frames.length;
    const framePath = path.join(
      workDir,
      `frame_${String(idx).padStart(5, '0')}.jpg`,
    );
    const nowWallMs = Date.now();
    const resolvedTs =
      ts ??
      (firstFrameTs !== null && firstFrameWallMs !== null
        ? firstFrameTs + (nowWallMs - firstFrameWallMs) / 1000
        : nowWallMs / 1000);
    if (firstFrameTs === null) {
      firstFrameTs = resolvedTs;
      firstFrameWallMs = nowWallMs;
    }
    lastFrameWallMs = nowWallMs;
    frames.push({ framePath, ts: resolvedTs });
    frameWriteChain = frameWriteChain.then(() => {
      fs.writeFileSync(framePath, Buffer.from(data, 'base64'));
    });
  };

  const captureStepBoundaryFrame = async () => {
    if (frames.length > 0 && Date.now() - lastFrameWallMs <= 250) {
      return;
    }
    try {
      const snap = await cdp.send('Page.captureScreenshot', {
        format: 'jpeg',
        quality: video.screencastQuality ?? 90,
      });
      if (snap?.data) {
        pushBase64Frame(snap.data, null);
      }
    } catch {
      // Ignore transient captureScreenshot errors during navigation
    }
  };

  const off = cdp.onEvent(
    'Page.screencastFrame',
    ({ data, metadata, sessionId }) => {
      pushBase64Frame(data, metadata?.timestamp ?? null);
      void cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
    },
  );

  const timeline = [];
  try {
    await cdp.send('Page.startScreencast', {
      format: 'jpeg',
      quality: video.screencastQuality ?? 90,
      everyNthFrame: 1,
    });
    await waitForCondition(() => frames.length > 0, 5000, 50).catch(() =>
      captureStepBoundaryFrame(),
    );

    const recWallStart = Date.now();
    for (const [index, step] of preparedSteps.entries()) {
      const startSec = (Date.now() - recWallStart) / 1000;
      const stepWallStart = Date.now();
      await captureStepBoundaryFrame();

      const setHud = (patch) => {
        if (!patch || typeof patch !== 'object') return;
        if (patch.hudPath !== undefined) step.hudPath = patch.hudPath;
        if (patch.hudExpect !== undefined) step.hudExpect = patch.hudExpect;
      };

      try {
        const result = await step.run({
          cdp,
          workDir,
          sleep,
          waitForCondition,
          setHud,
        });
        setHud(result);
      } catch (err) {
        const stepId = step.id || `step${index + 1}`;
        const failShotPath = path.join(workDir, `failure_${stepId}.png`);
        try {
          const shot = await cdp.send('Page.captureScreenshot', { format: 'png' });
          if (shot?.data) {
            fs.writeFileSync(failShotPath, Buffer.from(shot.data, 'base64'));
            err.failureScreenshotPath = failShotPath;
            err.message = `${err.message} (failure screenshot: ${failShotPath})`;
          }
        } catch {
          // Ignore screenshot failure if target crashed
        }
        throw err;
      }

      await captureStepBoundaryFrame();
      const afterRunElapsed = Date.now() - stepWallStart;
      const postHoldMs = step.postHoldMs ?? 1200;
      const audioTailMs = step.audioTailMs ?? 600;
      const targetStepMs = Math.max(
        step.minHoldMs ?? 1500,
        afterRunElapsed + postHoldMs,
        step.audioDur > 0 ? step.audioDur * 1000 + audioTailMs : 0,
      );
      const remainingMs = targetStepMs - afterRunElapsed;
      if (remainingMs > 0) {
        await sleep(remainingMs);
      }
      const endSec = (Date.now() - recWallStart) / 1000;
      timeline.push({ ...step, startSec, endSec });
    }
  } finally {
    await cdp.send('Page.stopScreencast').catch(() => {});
    off();
    await frameWriteChain;
  }

  if (frames.length === 0) {
    throw new Error('No screencast frames captured');
  }

  const lines = [];
  let sumBeforeLast = 0;
  for (let i = 0; i < frames.length - 1; i++) {
    const rawDelta = frames[i + 1].ts - frames[i].ts;
    // Allow long quiet voiceover holds without shrinking step durations and desyncing HUD/TTS.
    const dur = Math.max(0.03, Math.min(60.0, rawDelta));
    sumBeforeLast += dur;
    lines.push(`file '${frames[i].framePath}'`, `duration ${dur.toFixed(3)}`);
  }
  const plannedEndSec = timeline.at(-1)?.endSec ?? 0;
  const tailHold = Math.max(0.8, plannedEndSec - sumBeforeLast);
  const sumDur = sumBeforeLast + tailHold;
  lines.push(
    `file '${frames[frames.length - 1].framePath}'`,
    `duration ${tailHold.toFixed(3)}`,
    `file '${frames[frames.length - 1].framePath}'`,
  );
  const listPath = path.join(workDir, 'frames.txt');
  fs.writeFileSync(listPath, lines.join('\n'), 'utf8');

  const finalTotalSec = Math.max(sumDur, timeline.at(-1)?.endSec ?? 0);
  if (timeline.length > 0) {
    timeline[timeline.length - 1].endSec = finalTotalSec;
  }

  const probeDims = execFileSync(
    ffprobeBin,
    [
      '-v',
      'error',
      '-select_streams',
      'v:0',
      '-show_entries',
      'stream=width,height',
      '-of',
      'csv=s=x:p=0',
      frames[0].framePath,
    ],
    { encoding: 'utf8' },
  ).trim();
  const [rawW, rawH] = probeDims.split('x').map(Number);
  const targetW =
    video.maxWidth && rawW > video.maxWidth
      ? video.maxWidth - (video.maxWidth % 2)
      : rawW - (rawW % 2);
  const targetH = Math.round((rawH * targetW) / rawW);
  const evenH = targetH - (targetH % 2);
  const hudH = 184;
  const totalH = evenH + hudH;

  const assPath = path.join(workDir, 'hud.ass');
  const assLines = [
    '[Script Info]',
    'ScriptType: v4.00+',
    `PlayResX: ${targetW}`,
    `PlayResY: ${totalH}`,
    'WrapStyle: 2',
    'ScaledBorderAndShadow: yes',
    '',
    '[V4+ Styles]',
    'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
    'Style: Banner,PingFang SC,34,&H00FFE2B8,&H000000FF,&H0014171F,&H00000000,1,0,0,0,100,100,0,0,1,0,0,7,44,44,24,1',
    'Style: StepLine,PingFang SC,36,&H00FFFFFF,&H000000FF,&H0014171F,&H00000000,1,0,0,0,100,100,0,0,1,0,0,7,44,44,74,1',
    'Style: ExpectLine,PingFang SC,32,&H009AE6A3,&H000000FF,&H0014171F,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,44,44,124,1',
    '',
    '[Events]',
    'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',
    `Dialogue: 0,0:00:00.00,${toAssTime(finalTotalSec)},Banner,,0,0,0,,{\\pos(44,24)}${sanitizeAssText(banner)}`,
  ];

  for (const item of timeline) {
    const t0 = toAssTime(item.startSec);
    const t1 = toAssTime(item.endSec);
    if (item.hudPath) {
      assLines.push(
        `Dialogue: 1,${t0},${t1},StepLine,,0,0,0,,{\\pos(44,74)}${sanitizeAssText(item.hudPath)}`,
      );
    }
    if (item.hudExpect) {
      assLines.push(
        `Dialogue: 1,${t0},${t1},ExpectLine,,0,0,0,,{\\pos(44,124)}${sanitizeAssText(item.hudExpect)}`,
      );
    }
  }
  fs.writeFileSync(assPath, assLines.join('\n'), 'utf8');

  const outFps = video.fps ?? 15;
  const audioItems = timeline.filter((t) => Boolean(t.audioPath));
  const ffmpegArgs = ['-y', '-f', 'concat', '-safe', '0', '-i', listPath];
  for (const a of audioItems) {
    ffmpegArgs.push('-i', a.audioPath);
  }

  const videoFilter = `[0:v]fps=${outFps},scale=${targetW}:${evenH},setsar=1,pad=${targetW}:${totalH}:0:${hudH}:color=#14171f,ass='${assPath}'[vout]`;

  if (audioItems.length > 0) {
    const audioFilters = audioItems.map((item, i) => {
      const delayMs = Math.round(item.startSec * 1000);
      return `[${i + 1}:a]adelay=${delayMs}|${delayMs}[a${i + 1}]`;
    });
    const mixInputs = audioItems.map((_, i) => `[a${i + 1}]`).join('');
    const filterComplex = [
      videoFilter,
      ...audioFilters,
      `${mixInputs}amix=inputs=${audioItems.length}:duration=longest:normalize=0,apad[aout]`,
    ].join(';');
    ffmpegArgs.push(
      '-filter_complex',
      filterComplex,
      '-map',
      '[vout]',
      '-map',
      '[aout]',
      '-c:v',
      'libx264',
      '-crf',
      String(video.crf ?? 23),
      '-pix_fmt',
      'yuv420p',
      '-c:a',
      'aac',
      '-b:a',
      tts.audioBitrate ?? '64k',
      '-t',
      finalTotalSec.toFixed(2),
      outMp4Path,
    );
  } else {
    ffmpegArgs.push(
      '-vf',
      `fps=${outFps},scale=${targetW}:${evenH},setsar=1,pad=${targetW}:${totalH}:0:${hudH}:color=#14171f,ass='${assPath}'`,
      '-c:v',
      'libx264',
      '-crf',
      String(video.crf ?? 23),
      '-pix_fmt',
      'yuv420p',
      '-t',
      finalTotalSec.toFixed(2),
      outMp4Path,
    );
  }

  execFileSync(ffmpegBin, ffmpegArgs, { stdio: 'inherit' });

  if (cleanupWorkDir) {
    fs.rmSync(workDir, { recursive: true, force: true });
  }

  return {
    outMp4Path,
    bytes: fs.statSync(outMp4Path).size,
    durationSec: +finalTotalSec.toFixed(2),
    framesCount: frames.length,
    timeline: timeline.map(({ id, startSec, endSec, audioDur }) => ({
      id,
      startSec: +startSec.toFixed(2),
      endSec: +endSec.toFixed(2),
      audioDur: +audioDur.toFixed(2),
    })),
  };
}
