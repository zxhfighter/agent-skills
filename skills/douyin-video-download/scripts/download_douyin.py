#!/usr/bin/env python3
"""Douyin single-video download helpers (stdlib only).

Two jobs, matching SKILL.md's workflow:

- ``resolve``: extract a share URL from pasted Douyin share text and resolve
  the v.douyin.com short link to a video ID (reads the redirect Location
  header; the share page itself is a JS verification shell with no play URL).
- ``download``: download a signed douyinvod.com direct URL obtained from a
  parser such as SnapAny. The one real trap: the CDN answers ACCESS DENIED
  (a ~200-byte HTML page) when the request carries a snapany.com Referer,
  so this script never sends one.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)

SHARE_URL_RE = re.compile(
    r"https?://(?:v\.douyin\.com|www\.douyin\.com|www\.iesdouyin\.com|douyin\.com)/[^\s\"'<>，；]+"
)
VIDEO_ID_RE = re.compile(r"/video/(\d{10,25})")
REDIRECT_CODES = {301, 302, 303, 307, 308}


def extract_share_url(text: str) -> Optional[str]:
    """Pull the first Douyin URL out of pasted share text."""
    match = SHARE_URL_RE.search(text or "")
    if not match:
        return None
    return match.group(0).rstrip("/).,，。)）】」")


def parse_video_id(url: str) -> Optional[str]:
    """Extract the numeric video ID from a douyin/iesdouyin video URL."""
    match = VIDEO_ID_RE.search(url or "")
    return match.group(1) if match else None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102
        return None


def resolve_share_url(url: str) -> Dict[str, Any]:
    """Resolve a share URL to {share_url, resolved_url, video_id}."""
    direct_id = parse_video_id(url)
    if direct_id:
        return {"share_url": url, "resolved_url": url, "video_id": direct_id}

    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": MOBILE_UA}, method="GET")
    resolved = url
    try:
        with opener.open(req, timeout=20) as resp:
            resolved = resp.geturl()
    except urllib.error.HTTPError as err:
        if err.code in REDIRECT_CODES and err.headers.get("Location"):
            resolved = err.headers["Location"]
        else:
            raise
    return {"share_url": url, "resolved_url": resolved, "video_id": parse_video_id(resolved)}


def looks_like_html(prefix: bytes) -> bool:
    """True when the downloaded bytes are an HTML error page, not a video."""
    return prefix.lstrip()[:1] == b"<"


def has_ftyp_header(path: Path) -> bool:
    """True when the file starts with an MP4 ftyp box."""
    with open(path, "rb") as fh:
        head = fh.read(12)
    return len(head) >= 8 and head[4:8] == b"ftyp"


def probe_file(path: Path) -> Optional[Dict[str, Any]]:
    """ffprobe summary when ffprobe is available, else None."""
    if not shutil.which("ffprobe"):
        return None
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size",
            "-show_entries", "stream=codec_type,codec_name,width,height",
            "-of", "json", str(path),
        ],
        capture_output=True, text=True, timeout=60,
    )
    if result.returncode != 0:
        raise ValueError(f"ffprobe rejected the file: {result.stderr.strip()[:200]}")
    return json.loads(result.stdout)


def download_direct(url: str, output: Path, referer: str = "none") -> Dict[str, Any]:
    """Download a signed direct URL, enforcing the Referer rule, then verify."""
    if referer == "snapany":
        raise ValueError(
            "Refusing to send a snapany.com Referer: the douyinvod CDN answers "
            "ACCESS DENIED to it. Use 'none' or 'douyin'."
        )
    headers = {"User-Agent": DESKTOP_UA}
    if referer == "douyin":
        headers["Referer"] = "https://www.douyin.com/"

    output.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=headers)
    total = 0
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=output.parent,
            prefix=f".{output.name}.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
            with urllib.request.urlopen(req, timeout=120) as resp:
                while True:
                    chunk = resp.read(1024 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
                    total += len(chunk)
            fh.flush()
            os.fsync(fh.fileno())

        with open(tmp_path, "rb") as fh:
            prefix = fh.read(512)
        if looks_like_html(prefix):
            raise ValueError(
                "Downloaded an HTML error page instead of a video (likely ACCESS "
                "DENIED). Check the Referer rule and fetch a fresh direct URL."
            )
        if not has_ftyp_header(tmp_path):
            raise ValueError("Downloaded file has no MP4 ftyp header; not a valid MP4.")

        probe = probe_file(tmp_path)
        os.replace(tmp_path, output)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)

    return {
        "output_path": str(output),
        "video_id": parse_video_id(url),
        "bytes": total,
        "probe": probe,
    }


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_resolve = sub.add_parser("resolve", help="Resolve share text/URL to a video ID")
    p_resolve.add_argument("share", help="Pasted Douyin share text or a Douyin URL")

    p_download = sub.add_parser("download", help="Download a douyinvod direct URL")
    p_download.add_argument("--url", required=True, help="Signed direct MP4 URL (douyinvod.com)")
    p_download.add_argument("--output", required=True, help="Output .mp4 path")
    p_download.add_argument(
        "--referer", choices=["none", "douyin", "snapany"], default="none",
        help="Referer policy; 'snapany' is rejected on purpose (CDN ACCESS DENIED)",
    )

    args = parser.parse_args(argv)
    try:
        if args.command == "resolve":
            share_url = extract_share_url(args.share)
            if not share_url:
                raise ValueError("No Douyin URL found in the input.")
            result = resolve_share_url(share_url)
            if not result["video_id"]:
                raise ValueError(f"Could not resolve a video ID from {share_url}")
        else:
            result = download_direct(args.url, Path(args.output), referer=args.referer)
    except Exception as err:  # keep stdout machine-readable: errors go to stderr as JSON
        print(json.dumps({"success": False, "error": str(err)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps({"success": True, **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
