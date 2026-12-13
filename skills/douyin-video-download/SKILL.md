---
name: douyin-video-download
description: >
  Use when the user sends a Douyin share text, a v.douyin.com short link, or a
  douyin.com / iesdouyin.com video URL and wants the video itself as a local
  no-watermark MP4 file. Covers single-video download via SnapAny parsing plus
  a direct CDN download, with a yt-dlp-with-cookies fallback. Do not use for
  TikTok links, batch author-profile archiving, or fetching captions/comments.
version: 1.0.0
author: OpenClaw Agent
license: MIT
user-invocable: true
metadata:
  tags:
    - douyin
    - video
    - download
dependency:
  python: []  # stdlib only — no pyproject.toml change needed
  system:
    - ffprobe (optional, used for post-download verification when present)
  install_time: ~0 minutes
disable-model-invocation: true
---

# Downloading Douyin Videos

Download a single Douyin video to a local no-watermark MP4. The main route was
verified end-to-end on 2026-10-31 (test video: 1080×1920, 3:40, ~45 MB,
no watermark). Every alternative route below was actually tested on that
date; the failures are recorded so nobody re-tests them blind.

## Use This Skill When

- 用户粘贴抖音分享文案（含 `v.douyin.com` 短链）并想要视频文件本身。
- 用户给出 `douyin.com/video/<id>` 或 `iesdouyin.com/share/video/<id>` 链接并要求下载。
- 用户明确提到抖音下载、无水印下载、保存抖音视频。

## Do Not Use This Skill When

- 目标是 TikTok 链接（解析站对抖音/TikTok 的支持互不通用，见下方死路清单）。
- 用户要批量扒某个作者的主页/合集——那是另一条路线，见 "Batch Route" 一节的警告。
- 用户只要字幕、评论、封面或内容摘要，不需要视频文件。

## Inputs

Input:

- `share: string` — 抖音分享文案、短链或视频页 URL，任一形式均可
- `output_file?: string` — 输出 MP4 路径；默认 `./downloads/<video_id>.mp4`
- `cookies_file?: string` — 仅 fallback 路线需要，浏览器导出的 douyin.com cookies

Output:

- `output_path: string` — 落地文件路径
- `video_id: string`
- `bytes: number`
- `probe?: object` — ffprobe 得到的分辨率/时长/编码（装有 ffprobe 时）

## Default Workflow

### Step 1: 从分享文案解出 video ID

```bash
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/douyin-video-download/scripts/download_douyin.py resolve "<用户粘贴的整段分享文案或链接>"
```

脚本输出 JSON：`share_url`（提取到的短链）、`resolved_url`（短链跳转目标）、
`video_id`。原理：短链 302 到 `www.iesdouyin.com/share/video/<video_id>/...`，
读 `Location` 头即可，不要跟随跳转去抓页面正文——分享页是验证/JS 壳，
静态 HTML 里没有播放地址。

### Step 2: 用 SnapAny 解析出无水印直链（Agent 在浏览器里做）

打开 https://snapany.com/zh ，粘贴原始分享链接，解析后取最高画质的
无水印 MP4 直链（`douyinvod.com` 域名）。注意：

- 只要直链 URL 本身，**不要点页面里的下载按钮指望文件落地**——某些运行
  环境里浏览器下载捕获不落盘（实测报 `browser_download_not_started`）。
- 直链带签名、过期很快，拿到后立刻进入 Step 3，不要攒着。

### Step 3: 用脚本下载直链（成败关键在这一步）

```bash
uv run --project ~/projects/agent-skills python ~/projects/agent-skills/skills/douyin-video-download/scripts/download_douyin.py download --url "<douyinvod 直链>" --output ./downloads/<video_id>.mp4
```

脚本强制执行这条已验证的规则，并做下载后校验：

- 桌面版 Chrome UA；
- **绝不发送 snapany.com 的 Referer**——CDN 见到它会返回 `ACCESS DENIED`
  （一个约 200 字节的 HTML 错误页，伪装成下载成功）。不带 Referer，或
  带 `https://www.douyin.com/` 的 Referer，才放行。脚本默认不带，
  `--referer snapany` 会被直接拒绝；
- 校验文件头：HTML 开头或缺 MP4 `ftyp` 盒即判失败并删掉坏文件；
  装有 ffprobe 时再核一遍编码（H.264/AAC）、分辨率与时长。

### Step 4: 交付

把校验通过的 MP4 作为附件交付，并报 video ID、分辨率、时长、大小。

## Fallback Route: yt-dlp + cookies

SnapAny 不可用时才走这条（多一步喂 cookies，摩擦更大）：

```bash
uvx --from yt-dlp yt-dlp --cookies <cookies.txt> "<douyin 视频页 URL>"
```

Douyin extractor 本身可用，但会停在 "Fresh cookies (not necessarily
logged in) are needed"：先在浏览器访问一次 douyin.com，再导出 cookies
文件喂给它。测试版本：yt-dlp 2026.10.26。

## Batch Route（作者主页批量）: douyin-downloader — 真工具，当前不对口

- 仓库 https://github.com/jiji262/douyin-downloader （2026-10-31 核验：
  12.5K stars、MIT、仍在维护）。主页批量、图集、合集、音乐、SQLite 去重、
  断点重试、画质阶梯这些功能是真的强。
- **但其 README 明示：抖音接口风控目前已阻止 CLI 下载单个视频/图文/
  合集/音乐，刷新 Cookie、反复重试都无效**；主页下载只能尝试 Playwright
  浏览器兜底，不保证成功；且需交互式登录抓 Cookie 填 config.yml。
- 结论：单条下载不要用它；真要批量归档作者主页时，先拿一个主页实测
  浏览器兜底路线再承诺。

## Dead Ends — 2026-10-31 实测，重新验证前不要重试

| 路线 | 结果 |
|---|---|
| tiktokio.bio | 拒绝抖音链接（"Wrong link format"），只收 TikTok 格式 |
| greenvideo.cc | 页面明示"应相关要求，已暂停对该类链接的解析服务" |
| datatool.vip | 解析前有登录墙，无账号不可用 |
| douyin.wtf 公开 API（`/api`、`/api/hybrid`） | 返回 NOT_FOUND，已下线或迁移；其 Web UI 未复测，排位在 SnapAny 之后 |
| 直抓 iesdouyin 分享页 HTML | 只有验证/JS 壳，无播放地址；旧 `iteminfo` API 返回空 |
| cobalt.tools | 只支持 X/TikTok 等，不支持抖音（未实测，不声称支持） |

未实测的备选（主路线与 fallback 都失败时，按此顺序试）：
BestVideoW、cc.lee.sd、VidBee、Downni。

## Gotchas

- **Referer 陷阱是全流程唯一的真坑**：下载"成功"却得到 ~200 字节文件，
  先查 Referer 和文件头，不要怀疑直链本身。
- 直链签名过期极快：解析与下载必须连着做，中间不要隔长时间。
- 一次一条是已验证路径；播放列表/合集批量下载未验证，不要承诺。
- 只下载用户有权访问和保存的内容。

## Keeping This Skill Honest

某条标为可用的路线连续失败两次时，先把失败日期与现象补进本文件的
死路/实测记录，再切 fallback——不要默默换路线、让记录与现实脱节。
