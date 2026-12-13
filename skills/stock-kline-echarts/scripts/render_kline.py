#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import argparse
import pandas as pd
SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

from invest_core.data_utils.kline_loader import load_kline_from_file, load_kline_from_stdin
from invest_core.kline_chart_service import write_kline_chart_html
from invest_core.kline_service import fetch_kline_dataframe


def generate_kline_chart(symbol, market='AUTO', period='day', limit=100, output_file='kline.html', df=None):
    """
    生成 ECharts K 线图表
    
    Args:
        symbol: 股票代码
        market: 市场类型
        period: K 线周期
        limit: 数据点数
        output_file: 输出文件路径
        df: 可选的 DataFrame，如不传则从 API 获取
    
    Returns:
        str: 输出文件路径，失败返回 None
    """
    if df is None:
        df = fetch_kline_dataframe(symbol, market, period, limit)
        if df is None or (isinstance(df, dict) and "error" in df):
            error_msg = df.get("error", "Unknown error") if isinstance(df, dict) else "Failed to fetch data"
            print(f"❌ 数据获取失败: {error_msg}")
            return None

    if isinstance(df, list):
        df = pd.DataFrame(df)

    if not isinstance(df, pd.DataFrame) or df.empty:
        print("❌ 数据无效或为空")
        return None

    output_path = write_kline_chart_html(symbol, period, df, output_file=output_file)
    print(f"✅ K线图已生成: {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(description='ECharts K线图生成器')
    parser.add_argument('symbol', nargs='?', help='股票代码 (如: 600519, AAPL, 00700)，当 source=api 时必填')
    parser.add_argument('--market', default='AUTO', choices=['CN', 'HK', 'US', 'AUTO'])
    parser.add_argument('--period', default='day', choices=['day', 'week', 'month'])
    parser.add_argument('--limit', type=int, default=100)
    parser.add_argument('--output', default='kline.html')
    parser.add_argument('--source', default='api', choices=['api', 'file', 'stdin'], 
                        help='数据来源: api(腾讯API), file(本地文件), stdin(标准输入)')
    parser.add_argument('--data-file', help='当 source=file 时，指定 JSON 文件路径')
    args = parser.parse_args()

    # 数据获取
    df = None
    
    if args.source == 'stdin':
        data = load_kline_from_stdin()
        if data is None:
            print("❌ 从 stdin 读取数据失败，请检查输入格式")
            exit(1)
        df = pd.DataFrame(data)
    elif args.source == 'file':
        if not args.data_file:
            print("❌ 使用 --source file 时，必须指定 --data-file")
            exit(1)
        data = load_kline_from_file(args.data_file)
        if data is None:
            print("❌ 从文件读取数据失败，请检查输入格式")
            exit(1)
        df = pd.DataFrame(data)
    else:  # api
        if not args.symbol:
            print("❌ 使用 --source api 时，必须指定股票代码")
            exit(1)
        result = fetch_kline_dataframe(args.symbol, args.market, args.period, args.limit)
        if result is None or (isinstance(result, dict) and "error" in result):
            error_msg = result.get("error", "Unknown error") if isinstance(result, dict) else "Failed to fetch data"
            print(f"❌ 数据获取失败: {error_msg}")
            exit(1)
        df = result

    # 生成图表
    result = generate_kline_chart(args.symbol or "Unknown", args.market, args.period, args.limit, args.output, df=df)
    if result:
        print(f"📊 {result}")
    else:
        print("❌ 生成失败")
        exit(1)


if __name__ == "__main__":
    main()
