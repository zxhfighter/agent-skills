import json
import os
import sys
import argparse

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

from invest_core.sector_service import fetch_top_bottom_sectors

# 辅助脚本：获取行业热力数据，作为云图截图后的分析支撑


def format_sector_result(top_sectors, bottom_sectors, degraded=False, source=None, message=None):
    result = {
        "top": [{"name": s["name"], "change": s["change"]} for s in top_sectors],
        "bottom": [{"name": s["name"], "change": s["change"]} for s in bottom_sectors],
        "degraded": degraded,
    }
    if source is not None:
        result["source"] = source
    if message is not None:
        result["message"] = message
    return result


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="获取实时板块热力数据")
    parser.add_argument("--strict", action="store_true", help="严格模式：数据源失败时返回非 0 退出码")
    return parser.parse_args(argv if argv is not None else [])


def main(argv=None):
    args = parse_args(argv)
    try:
        result = fetch_top_bottom_sectors(limit=5)
    except Exception as exc:
        message = f"板块数据暂不可用，已降级为仅浏览器截图分析模式: {exc}"
        if args.strict:
            print(f"Error fetching sectors: {exc}", file=sys.stderr)
            return 1
        print(
            json.dumps(
                format_sector_result([], [], degraded=True, source="unavailable", message=message),
                ensure_ascii=False,
            )
        )
        return 0

    print(
        json.dumps(
            format_sector_result(result["top"], result["bottom"], degraded=False, source=result.get("source")),
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
