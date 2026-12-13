#!/usr/bin/env python3
"""
查询单只股票的技术指标数据

使用 TradingView Screener API 获取股票的技术指标信息。
"""

import argparse
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from utils import require_tvscreener

tvs = require_tvscreener()
from tvscreener import Market, StockField, StockScreener


def main() -> int:
    """
    返回码:
        0 - 成功
        1 - 未找到
        2 - 参数错误
    """
    p = argparse.ArgumentParser(description="查询单只股票的技术指标")
    p.add_argument("--symbol", default="HKEX:700", help="股票代码，如 HKEX:700")
    p.add_argument("--market", default="HONGKONG", help="市场枚举，如 HONGKONG/CHINA/AMERICA")
    p.add_argument("--csv", default="", help="CSV 输出路径（可选）")
    p.add_argument("--json", action="store_true", help="JSON 格式输出")
    args = p.parse_args()

    try:
        market = getattr(Market, args.market)
    except AttributeError:
        print(json.dumps({"error": f"无效的市场: {args.market}", "valid_markets": [m.name for m in Market]}), ensure_ascii=False)
        return 2

    try:
        ss = StockScreener()
        ss.set_markets(market)
        ss.set_range(0, 500)
        ss.select(
            StockField.NAME,
            StockField.PRICE,
            StockField.CHANGE_PERCENT,
            StockField.VOLUME,
            StockField.RELATIVE_STRENGTH_INDEX_14,
            StockField.MACD_LEVEL_12_26,
            StockField.MACD_SIGNAL_12_26,
            StockField.MACD_HIST,
            StockField.SIMPLE_MOVING_AVERAGE_20,
            StockField.SIMPLE_MOVING_AVERAGE_50,
            StockField.SIMPLE_MOVING_AVERAGE_200,
            StockField.EXPONENTIAL_MOVING_AVERAGE_20,
            StockField.EXPONENTIAL_MOVING_AVERAGE_50,
            StockField.EXPONENTIAL_MOVING_AVERAGE_200,
            StockField.BOLLINGER_UPPER_BAND_20,
            StockField.BOLLINGER_LOWER_BAND_20,
            StockField.STOCHASTIC_PERCENTK_14_3_3,
            StockField.STOCHASTIC_PERCENTD_14_3_3,
            StockField.AVERAGE_TRUE_RANGE_14,
            StockField.MOVING_AVERAGES_RATING,
            StockField.RECOMMENDATION_MARK,
        )

        token = args.symbol.split(":")[-1]
        ss.where(StockField.NAME == token)
        df = ss.get()

    except Exception as e:
        print(json.dumps({"error": f"API 请求失败: {str(e)}"}), ensure_ascii=False)
        return 2

    if df is None or df.empty:
        print(json.dumps({"symbol": args.symbol, "found": False}), ensure_ascii=False)
        return 1

    row = df[df["Symbol"] == args.symbol]
    if row.empty:
        row = df[df["Name"].astype(str) == token]

    if row.empty:
        print(json.dumps({"symbol": args.symbol, "found": False}), ensure_ascii=False)
        return 1

    payload = row.iloc[0].to_dict()

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, default=str, indent=2))
    else:
        for key, value in payload.items():
            print(f"{key}: {value}")

    if args.csv:
        row.to_csv(args.csv, index=False)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
