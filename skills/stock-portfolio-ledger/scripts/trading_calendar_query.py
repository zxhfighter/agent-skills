#!/usr/bin/env python3

import argparse
import json
import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))

from invest_core.trading_calendar import query_trading_calendar


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=None, help="查询日期 (YYYY-MM-DD)，默认今天")
    args = parser.parse_args()
    print(json.dumps(query_trading_calendar(args.date), ensure_ascii=False, indent=2))
