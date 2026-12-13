#!/usr/bin/env python3
"""
SeedHub CLI - 影视资源搜索 & 下载链接提取

搜索 SeedHub (seedhub.cc) 影视资源，自动提取夸克网盘等下载链接。
"""

import sys
import os
import re
import json
import time
import argparse
import urllib.parse
from datetime import datetime, timedelta
from typing import Optional, Any
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import cloudscraper
except ImportError:
    print("❌ 缺少依赖: cloudscraper")
    print("   安装: uv add cloudscraper")
    sys.exit(1)

SEEDHUB_BASE = "https://www.seedhub.cc"
CACHE_DIR = os.path.expanduser("~/.cache/seedhub")
CACHE_TTL = timedelta(hours=1)

MAX_RETRIES = 3
RETRY_DELAY = 2


def ensure_cache_dir():
    """确保缓存目录存在"""
    os.makedirs(CACHE_DIR, exist_ok=True)


def get_cache(key: str) -> Optional[Any]:
    """获取缓存"""
    ensure_cache_dir()
    cache_file = os.path.join(CACHE_DIR, f"{key}.json")
    if not os.path.exists(cache_file):
        return None
    
    try:
        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # 检查是否过期
        cached_at = datetime.fromisoformat(data.get("cached_at", "2000-01-01"))
        if datetime.now() - cached_at > CACHE_TTL:
            return None
        return data.get("result")
    except Exception:
        return None


def set_cache(key: str, result: Any):
    """设置缓存"""
    ensure_cache_dir()
    cache_file = os.path.join(CACHE_DIR, f"{key}.json")
    try:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump({
                "cached_at": datetime.now().isoformat(),
                "result": result
            }, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def create_scraper():
    return cloudscraper.create_scraper()


def request_with_retry(url: str, method: str = "GET", **kwargs) -> cloudscraper.CloudScraper:
    """带重试的请求"""
    scraper = create_scraper()
    last_error = None
    
    for attempt in range(MAX_RETRIES):
        try:
            if method.upper() == "GET":
                r = scraper.get(url, timeout=30, **kwargs)
            else:
                r = scraper.post(url, timeout=30, **kwargs)
            
            if r.status_code == 200:
                return r
            elif r.status_code == 429:
                time.sleep(RETRY_DELAY * (attempt + 1))
                last_error = f"429 Too Many Requests"
                continue
            elif r.status_code >= 500:
                time.sleep(RETRY_DELAY * (attempt + 1))
                last_error = f"Server Error: {r.status_code}"
                continue
            else:
                return r
        except Exception as e:
            last_error = str(e)
            time.sleep(RETRY_DELAY * (attempt + 1))
    
    print(f"❌ 请求失败 ({MAX_RETRIES}次尝试): {last_error}", file=sys.stderr)
    return None


def search(keyword: str, limit: int = 20) -> list[dict]:
    """搜索影视资源，返回结果列表"""
    cache_key = f"search_{keyword}_{limit}"
    cached = get_cache(cache_key)
    if cached:
        return cached
    
    url = f"{SEEDHUB_BASE}/s/{urllib.parse.quote(keyword)}/"

    r = request_with_retry(url)
    if not r or r.status_code != 200:
        print(f"❌ HTTP 错误: {r.status_code if r else '请求失败'}", file=sys.stderr)
        return []

    html = r.text

    # Parse movie cards
    movies = re.findall(
        r'title="([^"]+)"[^>]*class="image"[^>]*href="(/movies/\d+)/?"', html
    )
    infos = re.findall(
        r"<li>(\d{4}\s*/\s*(?:电影|剧集|动漫)[^<]*)</li>", html
    )
    ratings = re.findall(
        r'豆瓣评分:\s*<a[^>]*>([^<]+)</a>', html
    )

    results = []
    for i, (title, path) in enumerate(movies[:limit]):
        m = re.search(r"/movies/(\d+)/?", path)
        movie_id = m.group(1) if m else "unknown"
        results.append({
            "title": title,
            "info": infos[i].strip() if i < len(infos) else "",
            "rating": ratings[i] if i < len(ratings) else "?",
            "id": movie_id,
            "url": f"{SEEDHUB_BASE}/movies/{movie_id}/",
        })

    set_cache(cache_key, results)
    return results


def resolve_quark_link(item: dict) -> Optional[dict]:
    """解析单个夸克链接（用于并发执行）"""
    try:
        redirect_url = f"{SEEDHUB_BASE}{item['path']}"
        r = request_with_retry(redirect_url, allow_redirects=True)
        if not r:
            return None
        actual_links = re.findall(r'(https?://pan\.quark\.cn[^\s<"]+)', r.text)
        if actual_links:
            result = item.copy()
            result["url"] = actual_links[0]
            return result
    except Exception:
        pass
    return None


def get_links(movie_id: str, quark_limit: int = 10) -> dict:
    """获取电影的下载链接"""
    movie_id = movie_id.strip("/").split("/")[-1]
    url = f"{SEEDHUB_BASE}/movies/{movie_id}/"

    r = request_with_retry(url)
    if not r or r.status_code != 200:
        print(f"❌ HTTP 错误: {r.status_code if r else '请求失败'}", file=sys.stderr)
        return {}

    html = r.text

    # Extract title
    title_match = re.search(r"<h1[^>]*>.*?#</a>\s*([^<]+)", html)
    title = title_match.group(1).strip() if title_match else "未知标题"

    # Extract all link_start URLs
    all_hrefs = re.findall(
        r'href="(/link_start/\?redirect_to=pan_id_\d+&movie_title=[^"]+)"', html
    )

    # Deduplicate
    seen = set()
    unique_links = []
    for link in all_hrefs:
        if link not in seen:
            seen.add(link)
            unique_links.append(link)

    # Classify links by type
    classified = {
        "title": title,
        "quark": [],
        "baidu": [],
        "aliyun": [],
        "uc": [],
        "xunlei": [],
        "magnet": re.findall(r'(magnet:\?xt=[^\s<"]+)', html),
        "thunder": re.findall(r'(thunder://[^\s<"]+)', html),
        "ed2k": re.findall(r'(ed2k://[^\s<"]+)', html),
    }

    for link in unique_links:
        esc_link = re.escape(link)
        pattern = rf'(.{{0,300}}href="{esc_link}".{{0,100}})'
        match = re.search(pattern, html)
        if not match:
            continue

        context = match.group(1)
        dl_match = re.search(r'data-link="([^"]+)"', context)
        link_type = dl_match.group(1) if dl_match else "unknown"
        title_match = re.search(r'title="([^"]+)"', context)
        desc = title_match.group(1) if title_match else ""

        if "quark" in link_type.lower():
            classified["quark"].append({"path": link, "desc": desc})
        elif "baidu" in link_type.lower():
            classified["baidu"].append({"path": link, "desc": desc})
        elif "alipan" in link_type.lower() or "aliyun" in link_type.lower():
            classified["aliyun"].append({"path": link, "desc": desc})
        elif "uc" in link_type.lower():
            classified["uc"].append({"path": link, "desc": desc})
        elif "xunlei" in link_type.lower():
            classified["xunlei"].append({"path": link, "desc": desc})

    # 并发解析夸克链接
    resolved_quark = []
    quark_items = classified["quark"][:quark_limit]
    if quark_items:
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(resolve_quark_link, item): item for item in quark_items}
            for future in as_completed(futures):
                result = future.result()
                if result:
                    resolved_quark.append(result)

    classified["quark_resolved"] = resolved_quark
    return classified


def clean_desc(desc: str, max_len: int = 60) -> str:
    """清理资源描述"""
    desc = re.sub(r"(今天|昨天)", "", desc)
    desc = re.sub(r"提取码[：:]\s*[A-Za-z0-9]+", "", desc)
    desc = desc.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return desc[:max_len] if len(desc) > max_len else desc


def cmd_search(args):
    """搜索命令"""
    keyword = args.keyword
    print(f"🔍 搜索: {keyword}")

    results = search(keyword, limit=args.limit)

    if not results:
        print("❌ 未找到相关结果")
        return

    print(f"\n找到 {len(results)} 个结果:\n")

    for i, item in enumerate(results, 1):
        print(f"{i}. {item['title']}")
        print(f"   📅 {item['info'] or 'N/A'} | ⭐ 豆瓣 {item['rating']}")
        print(f"   📌 ID: {item['id']}")
        print()


def cmd_links(args):
    """获取下载链接"""
    movie_id = args.movie_id
    print(f"🎬 获取下载链接...")

    data = get_links(movie_id, quark_limit=args.limit)

    if not data:
        print("❌ 获取失败")
        return

    print(f"📽️ {data['title']}")
    print("━" * 50)

    found = False

    if data.get("quark_resolved"):
        found = True
        total = len(data["quark"])
        resolved = data["quark_resolved"]
        print(f"\n🔗 夸克网盘 ({total}个, 已解析{len(resolved)}个):")
        for item in resolved:
            print(f"   • {clean_desc(item['desc'])}")
            print(f"     {item['url']}")

    if data.get("baidu"):
        found = True
        print(f"\n📦 百度网盘 ({len(data['baidu'])}个):")
        for item in data["baidu"][:5]:
            print(f"   • {clean_desc(item['desc'], 50)}")

    if data.get("aliyun"):
        found = True
        print(f"\n📦 阿里云盘 ({len(data['aliyun'])}个):")
        for item in data["aliyun"][:5]:
            print(f"   • {clean_desc(item['desc'], 50)}")

    if data.get("uc"):
        found = True
        print(f"\n📦 UC网盘 ({len(data['uc'])}个):")
        for item in data["uc"][:3]:
            print(f"   • {clean_desc(item['desc'], 50)}")

    if data.get("magnet"):
        found = True
        print(f"\n🧲 磁力链接 ({len(data['magnet'])}个):")
        for link in data["magnet"][:5]:
            print(f"   {link[:80]}...")

    if data.get("thunder"):
        found = True
        print(f"\n⚡ 迅雷链接 ({len(data['thunder'])}个):")
        for link in data["thunder"][:5]:
            print(f"   {link[:80]}...")

    if not found:
        print("❌ 未找到下载链接")
    else:
        print(f"\n💡 夸克链接已自动解析为可直接访问的 URL")


def main():
    parser = argparse.ArgumentParser(
        description="SeedHub CLI - 影视资源搜索 & 下载链接提取",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s search 怪奇物语
  %(prog)s search "至尊马蒂" --limit 5
  %(prog)s links 119254
  %(prog)s links 129054 --limit 20
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # search
    sp_search = subparsers.add_parser("search", aliases=["s"], help="搜索影视资源")
    sp_search.add_argument("keyword", help="搜索关键词")
    sp_search.add_argument("--limit", "-n", type=int, default=20, help="最大结果数 (默认: 20)")
    sp_search.set_defaults(func=cmd_search)

    # links
    sp_links = subparsers.add_parser("links", aliases=["l"], help="获取下载链接")
    sp_links.add_argument("movie_id", help="电影 ID (从搜索结果获取)")
    sp_links.add_argument("--limit", "-n", type=int, default=10, help="解析的夸克链接数 (默认: 10)")
    sp_links.set_defaults(func=cmd_links)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
