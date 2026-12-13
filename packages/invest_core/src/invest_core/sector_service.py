from __future__ import annotations

import time

import requests

RETRY_DELAYS = [0.0, 0.5, 1.0]
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Accept": "application/json,text/plain,*/*",
    "Referer": "https://quote.eastmoney.com/",
}
EASTMONEY_URL = "https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz={limit}&po={order}&np=1&fltt=2&inv=2&fid=f3&fs=m:90+t:2&fields=f12,f14,f2,f3,f62"
SINA_URL = "http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData?page=1&num={limit}&sort=chg&asc={asc}&node=hangye_zl"


def request_json(url, timeout=5):
    last_error = None
    for delay in RETRY_DELAYS:
        if delay:
            time.sleep(delay)
        try:
            response = requests.get(url, timeout=timeout, headers=DEFAULT_HEADERS)
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f"{url} 请求失败: {last_error}")


def _normalize_eastmoney_item(item):
    if not isinstance(item, dict):
        raise ValueError("东方财富板块项格式异常")
    if "f14" not in item or "f3" not in item:
        raise ValueError("东方财富板块项缺少关键字段")
    return {"name": item["f14"], "change": item["f3"]}


def _normalize_sina_item(item):
    if not isinstance(item, dict):
        raise ValueError("新浪板块项格式异常")
    if "name" not in item or "chg" not in item:
        raise ValueError("新浪板块项缺少关键字段")
    return {"name": item["name"], "change": float(item["chg"])}


def _fetch_eastmoney_sectors(limit=5):
    top_raw = request_json(EASTMONEY_URL.format(limit=limit, order=1), timeout=5)
    bottom_raw = request_json(EASTMONEY_URL.format(limit=limit, order=0), timeout=5)

    top_diff = top_raw.get("data", {}).get("diff")
    bottom_diff = bottom_raw.get("data", {}).get("diff")
    if not isinstance(top_diff, list) or not isinstance(bottom_diff, list):
        raise ValueError("东方财富板块接口返回格式异常")

    result = {
        "top": [_normalize_eastmoney_item(item) for item in top_diff[:limit]],
        "bottom": [_normalize_eastmoney_item(item) for item in bottom_diff[:limit]],
        "source": "eastmoney",
    }
    if not result["top"] or not result["bottom"]:
        raise ValueError("东方财富板块接口返回空数据")
    return result


def _fetch_sina_sectors(limit=5):
    top_raw = request_json(SINA_URL.format(limit=limit, asc=0), timeout=5)
    bottom_raw = request_json(SINA_URL.format(limit=limit, asc=1), timeout=5)
    if not isinstance(top_raw, list) or not isinstance(bottom_raw, list):
        raise ValueError("新浪板块接口返回格式异常")

    result = {
        "top": [_normalize_sina_item(item) for item in top_raw[:limit]],
        "bottom": [_normalize_sina_item(item) for item in bottom_raw[:limit]],
        "source": "sina",
    }
    if not result["top"] or not result["bottom"]:
        raise ValueError("新浪板块接口返回空数据")
    return result


def fetch_top_bottom_sectors(limit=5):
    errors = []
    for fetcher in (_fetch_eastmoney_sectors, _fetch_sina_sectors):
        try:
            return fetcher(limit=limit)
        except Exception as exc:
            errors.append(str(exc))
    raise RuntimeError("板块热力数据获取失败: " + " | ".join(errors))


def fetch_top_sectors(limit=3):
    result = fetch_top_bottom_sectors(limit=limit)
    return [{"name": item["name"], "pct": item["change"]} for item in result["top"][:limit]]
