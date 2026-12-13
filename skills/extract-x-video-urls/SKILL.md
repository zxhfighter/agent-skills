---
name: extract-x-video-urls
description: >
  Extract direct video playback URLs from X/Twitter posts, including X Articles
  with embedded videos. Use when the user asks for video URLs, MP4 variants, HLS
  playlists, media IDs, or download links from an x.com/twitter.com post or article.
disable-model-invocation: true
---

# Extract X Video URLs

Use this skill to extract direct video URLs from X posts and X Articles.

## Core Workflow

1. Normalize the input URL.
   - `/article/<post_id>` and `/status/<post_id>` can refer to the same top-level post.
   - If a tool rejects `/article/...`, retry as `/status/<post_id>`.
2. Fetch the raw post JSON through FxTwitter:
   ```bash
   python3 scripts/extract_x_video_urls.py "https://x.com/user/status/123"
   ```
3. Read video media from both places:
   - Ordinary post videos: `tweet.media.videos`
   - X Article embedded videos: `tweet.article.media_entities[]` where `media_info.__typename == "ApiVideo"`
4. For each video, return:
   - `media_id`
   - thumbnail / preview image
   - duration
   - all `variants`
   - best MP4 variant, defined as `content_type == "video/mp4"` with highest bitrate
   - HLS URL, defined as `content_type == "application/x-mpegURL"`

## Browser Verification

When the user asks to reuse Chrome login state or verify visible videos:

1. Use the Chrome browser skill.
2. Open the X URL in Chrome.
3. Confirm page text is visible and `document.querySelectorAll("video")` finds the expected videos.
4. Expect `<video>` sources to be `blob:https://x.com/...`; do not treat blob URLs as reusable playback URLs.
5. Use the script/FxTwitter JSON for durable `video.twimg.com` URLs.

## Notes

- X Article videos can be missed by tweet-only extractors because they live in `article.media_entities`, not only in top-level `media`.
- Cobalt and other download sites may not recognize `/article/.../media/...` links. If direct download is needed and MP4 variants are already known, open the best MP4 URL in Chrome and trigger the browser's default media download.
- Only fetch or download content the user is authorized to access.
