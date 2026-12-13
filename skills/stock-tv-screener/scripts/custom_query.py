#!/usr/bin/env python3
"""
自定义查询脚本

支持灵活的字段选择和过滤条件查询。
"""

import argparse
import json
import re
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from utils import require_tvscreener

tvs = require_tvscreener()
from tvscreener import Market, StockField, StockScreener


OPS = [">=", "<=", "!=", ">", "<", "="]

ERROR_INVALID_FILTER = 2
ERROR_API_FAILED = 3


def parse_field(token: str):
    """解析字段名，支持 interval 语法"""
    if "|" in token:
        name, interval = token.split("|", 1)
        base = getattr(StockField, name)
        return base.with_interval(interval)
    return getattr(StockField, token)


def parse_value(v: str, force_string: bool = False):
    """解析过滤值"""
    if force_string:
        return v
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    return v


def apply_filter(ss: StockScreener, expr: str):
    """应用过滤条件"""
    op = next((o for o in OPS if o in expr), None)
    if not op:
        raise ValueError(f"无效的过滤条件: {expr}")

    left, right = expr.split(op, 1)
    left = left.strip()
    force_string = left in {"NAME", "ACTIVE_SYMBOL", "EXCHANGE"}
    right = parse_value(right.strip(), force_string=force_string)
    field = parse_field(left)

    if op == "=":
        ss.where(field == right)
    elif op == "!=":
        ss.where(field != right)
    elif op == ">":
        ss.where(field > right)
    elif op == "<":
        ss.where(field < right)
    elif op == ">=":
        ss.where(field >= right)
    elif op == "<=":
        ss.where(field <= right)


def main() -> int:
    """
    返回码:
        0 - 成功
        1 - 未找到
        2 - 参数错误
        3 - API 请求失败
    """
    p = argparse.ArgumentParser(description="自定义 tvscreener 查询")
    p.add_argument("--market", default="HONGKONG", help="市场枚举，如 HONGKONG/CHINA/AMERICA")
    p.add_argument("--symbol", default="", help="精确股票代码，如 HKEX:700")
    p.add_argument("--fields", default="", help="逗号分隔的字段名")
    p.add_argument("--filter", action="append", default=[], help="过滤条件，如 PRICE>100")
    p.add_argument("--limit", type=int, default=100, help="返回数量限制")
    p.add_argument("--csv", default="", help="CSV 输出路径")
    p.add_argument("--json", action="store_true", help="JSON 格式输出")
    args = p.parse_args()

    try:
        market = getattr(Market, args.market)
    except AttributeError:
        print(json.dumps({"error": f"无效的市场: {args.market}", "valid_markets": [m.name for m in Market]}), ensure_ascii=False)
        return ERROR_INVALID_FILTER

    try:
        ss = StockScreener()
        ss.set_markets(market)
        ss.set_range(0, args.limit)

        if args.fields:
            field_tokens = [x.strip() for x in args.fields.split(",") if x.strip()]
            selected = [parse_field(x) for x in field_tokens]
            ss.select(*selected)
        else:
            ss.select(
                StockField.NAME,
                StockField.PRICE,
                StockField.CHANGE_PERCENT,
                StockField.VOLUME,
            )

        for f in args.filter:
            try:
                apply_filter(ss, f)
            except (ValueError, AttributeError) as e:
                print(json.dumps({"error": f"过滤条件错误: {str(e)}", "filter": f}), ensure_ascii=False)
                return ERROR_INVALID_FILTER

        df = ss.get()

    except Exception as e:
        print(json.dumps({"error": f"API 请求失败: {str(e)}"}), ensure_ascii=False)
        return ERROR_API_FAILED

    if args.symbol:
        token = args.symbol.split(":")[-1]
        row = df[df["Symbol"] == args.symbol]
        if row.empty and "Name" in df.columns:
            row = df[df["Name"].astype(str) == token]
        df = row

    if df is None or df.empty:
        print(json.dumps({"found": False}), ensure_ascii=False)
        return 1

    if args.csv:
        df.to_csv(args.csv, index=False)

    if args.json:
        print(df.to_json(orient="records", force_ascii=False, indent=2))
    else:
        print(df.to_string())

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
