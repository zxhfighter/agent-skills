#!/usr/bin/env python3
"""Extract X/Twitter video variants from FxTwitter JSON."""

import json
import re
import sys
import urllib.request
from typing import Any, Dict, List, Optional


def parse_x_url(value: str) -> Optional[Dict[str, str]]:
    match = re.search(r"(?:x|twitter)\.com/([^/]+)/(?:(?:status)|(?:article))/(\d{10,25})", value)
    if match:
        return {"username": match.group(1), "post_id": match.group(2)}
    match = re.search(r"(\d{10,25})", value)
    if match:
        return {"username": "", "post_id": match.group(1)}
    return None


def fetch_json(url: str) -> Dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def best_mp4(variants: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    mp4s = [v for v in variants if v.get("content_type") == "video/mp4" and v.get("url")]
    if not mp4s:
        return None
    return max(mp4s, key=lambda v: int(v.get("bit_rate") or v.get("bitrate") or 0))


def hls_variant(variants: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    for variant in variants:
        if variant.get("content_type") == "application/x-mpegURL" and variant.get("url"):
            return variant
    return None


def video_from_article_entity(entity: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    media_info = entity.get("media_info") or {}
    if media_info.get("__typename") != "ApiVideo":
        return None
    variants = media_info.get("variants") or []
    preview = media_info.get("preview_image") or {}
    return {
        "source": "article.media_entities",
        "media_id": str(entity.get("media_id") or ""),
        "media_key": entity.get("media_key"),
        "duration_millis": media_info.get("duration_millis"),
        "thumbnail": preview.get("original_img_url"),
        "width": preview.get("original_img_width"),
        "height": preview.get("original_img_height"),
        "variants": variants,
        "best_mp4": best_mp4(variants),
        "hls": hls_variant(variants),
    }


def video_from_top_level(video: Dict[str, Any]) -> Dict[str, Any]:
    variants = video.get("variants") or []
    return {
        "source": "tweet.media.videos",
        "url": video.get("url"),
        "duration": video.get("duration"),
        "thumbnail": video.get("thumbnail_url"),
        "variants": variants,
        "best_mp4": best_mp4(variants),
        "hls": hls_variant(variants),
    }


def extract_videos(tweet: Dict[str, Any]) -> List[Dict[str, Any]]:
    videos: List[Dict[str, Any]] = []
    for item in (tweet.get("media") or {}).get("videos") or []:
        videos.append(video_from_top_level(item))
    for entity in (tweet.get("article") or {}).get("media_entities") or []:
        video = video_from_article_entity(entity)
        if video:
            videos.append(video)
    return videos


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: extract_x_video_urls.py <x_post_or_article_url>", file=sys.stderr)
        return 2

    parsed = parse_x_url(sys.argv[1])
    if not parsed:
        print(json.dumps({"error": "Cannot parse X URL"}, ensure_ascii=False))
        return 1

    username = parsed["username"]
    post_id = parsed["post_id"]
    if not username:
        print(json.dumps({"error": "Username is required for FxTwitter API URL"}, ensure_ascii=False))
        return 1

    api_url = f"https://api.fxtwitter.com/{username}/status/{post_id}"
    payload = fetch_json(api_url)
    tweet = payload.get("tweet") or {}
    videos = extract_videos(tweet)

    print(json.dumps({
        "input_url": sys.argv[1],
        "api_url": api_url,
        "post_id": post_id,
        "title": (tweet.get("article") or {}).get("title"),
        "video_count": len(videos),
        "videos": videos,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
