#!/usr/bin/env python3
"""Two-speaker Chinese podcast builder: dialogue JSON -> single MP3.

Input JSON: {"title": str, "segments": [{"s": "M"|"F", "t": "文本"}, ...]}
Voices/rate/pitch are set per speaker key below.
Requires: edge_tts + ffmpeg. Call with an ABSOLUTE interpreter path that has
edge_tts installed (see gotchas.md #6), e.g. /usr/bin/python3.
"""
import asyncio, json, os, subprocess, sys
import edge_tts

BASE = os.path.dirname(os.path.abspath(__file__))
DIALOGUE = sys.argv[1] if len(sys.argv) > 1 else "dialogue.json"
OUT = sys.argv[2] if len(sys.argv) > 2 else "podcast.mp3"
SPEAKERS = {
    "M": {"voice": "zh-CN-YunyangNeural", "rate": "-4%", "pitch": "-2Hz"},
    "F": {"voice": "zh-CN-XiaoxiaoNeural", "rate": "+4%", "pitch": "+3Hz"},
}
GAP_SEC = 0.32

with open(DIALOGUE, encoding="utf-8") as f:
    data = json.load(f)
segs = data["segments"]
parts = os.path.join(BASE, "parts")
os.makedirs(parts, exist_ok=True)


async def synth(sem, i, seg, attempts=4):
    sp = SPEAKERS[seg["s"]]
    p = os.path.join(parts, f"{i:03d}_{seg['s']}.mp3")
    if os.path.exists(p) and os.path.getsize(p) > 800:
        return p
    for a in range(attempts):
        try:
            async with sem:
                await edge_tts.Communicate(seg["t"], sp["voice"],
                                           rate=sp["rate"], pitch=sp["pitch"]).save(p)
            if os.path.getsize(p) > 800:
                return p
            raise RuntimeError("empty")
        except Exception as e:
            print(f"retry {i} ({a+1}/{attempts}): {e}", file=sys.stderr)
            if os.path.exists(p):
                os.remove(p)
            await asyncio.sleep(1.5 + a)
    raise RuntimeError(f"segment {i} failed")


async def main():
    sem = asyncio.Semaphore(3)   # INSIDE the running loop (see gotchas.md #5)
    paths = [await synth(sem, i, s) for i, s in enumerate(segs)]
    sil = os.path.join(parts, "sil.mp3")
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                    "-t", str(GAP_SEC), "-c:a", "libmp3lame", "-b:a", "64k", sil],
                   check=True, capture_output=True)
    lst = os.path.join(BASE, "concat.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for p in paths:
            f.write(f"file '{p}'\nfile '{sil}'\n")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c:a", "libmp3lame", "-b:a", "64k", "-ar", "24000", "-ac", "1",
                    "-metadata", f"title={data.get('title','podcast')}", OUT],
                   check=True, capture_output=True)
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", OUT],
                         capture_output=True, text=True).stdout.strip()
    print(f"OK {OUT}  duration={float(dur):.1f}s  size={os.path.getsize(OUT)/1048576:.2f}MB")

asyncio.run(main())
