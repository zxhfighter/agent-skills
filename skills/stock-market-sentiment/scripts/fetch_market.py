#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import logging

import pandas as pd

from invest_core.market_sentiment import Colors, colorful_print, fetch_market_indices

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description='实时获取A股、港股、美股大盘指数状态')
    parser.add_argument('--raw', action='store_true', help='直接打印原始 DataFrame')
    parser.add_argument('--json', action='store_true', help='以 JSON 格式输出数据')
    args = parser.parse_args()

    df = fetch_market_indices()

    if df is not None and not df.empty:
        if args.json:
            print(df.to_json(orient='records', force_ascii=False, indent=2))
        elif args.raw:
            pd.set_option('display.unicode.ambiguous_as_wide', True)
            pd.set_option('display.unicode.east_asian_width', True)
            pd.set_option('display.width', 1000)
            print(df.to_string(index=False))
        else:
            colorful_print(df)
    else:
        if args.json:
            print("[]")
        else:
            print("未获取到有效的大盘数据。")


if __name__ == "__main__":
    main()
