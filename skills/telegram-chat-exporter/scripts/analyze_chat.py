#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram 聊天记录基础分析工具
- 统计消息总数、每日消息量
- 找出最活跃用户
- 统计高频词
- 输出活跃时段分布
"""

import os
import json
import argparse
from collections import Counter, defaultdict
from datetime import datetime

import pandas as pd

def load_data(input_path):
    """从 JSON 或 CSV 加载数据"""
    ext = os.path.splitext(input_path)[1].lower()
    if ext == '.json':
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        df = pd.DataFrame(data)
    elif ext == '.csv':
        df = pd.read_csv(input_path, encoding='utf-8')
    else:
        raise ValueError(f"不支持的文件格式: {ext}")
    return df

def basic_stats(df):
    """基础统计"""
    stats = {}
    stats['total_messages'] = len(df)
    stats['total_senders'] = df['sender_id'].nunique()
    stats['messages_with_text'] = df['text'].notna().sum()
    stats['messages_with_media'] = df['has_media'].sum()
    stats['reply_messages'] = df['reply_to_msg_id'].notna().sum()

    # 时间范围
    if 'date' in df.columns and not df['date'].empty:
        df['date'] = pd.to_datetime(df['date'])
        stats['start_date'] = df['date'].min().strftime('%Y-%m-%d %H:%M:%S')
        stats['end_date'] = df['date'].max().strftime('%Y-%m-%d %H:%M:%S')

    return stats

def top_active_users(df, top_n=20):
    """获取最活跃用户榜单"""
    user_counts = df.groupby(['sender_id', 'sender_name']).size()\
        .reset_index(name='count')\
        .sort_values('count', ascending=False)\
        .head(top_n)
    return user_counts

def hourly_distribution(df):
    """按小时统计消息分布"""
    if 'date' not in df.columns:
        return None
    df['date'] = pd.to_datetime(df['date'])
    df['hour'] = df['date'].dt.hour
    hourly = df.groupby('hour').size().to_dict()
    return hourly

def daily_trend(df):
    """按日统计消息趋势"""
    if 'date' not in df.columns:
        return None
    df['date'] = pd.to_datetime(df['date'])
    daily = df.groupby(df['date'].dt.date).size()
    return daily

def get_top_words(df, stop_words=None, top_n=50):
    """统计高频词"""
    if stop_words is None:
        stop_words = set([
            '的', '了', '和', '是', '在', '我', '有', '也', '就', '不',
            '都', '说', '要', '去', '会', '可以', '这个', '就是', '还是',
            '但是', '如果', '一个', '什么', '没有', '我们', '你们', '他们',
            'https', 'http', 'com', 'www', 'org', 'io', 'html', 'pdf',
        ])

    words = []
    for text in df['text'].dropna():
        if not isinstance(text, str):
            continue
        # 简单分词，按空格分割
        tokens = text.lower().split()
        for token in tokens:
            token = token.strip('.,!?()[]{}":;，。？！（）【】')
            if len(token) > 1 and token not in stop_words and not token.startswith('http'):
                words.append(token)

    counter = Counter(words)
    return counter.most_common(top_n)

def main():
    parser = argparse.ArgumentParser(description='Telegram 聊天记录基础分析')
    parser.add_argument('input', help='输入文件路径 (.json 或 .csv)')
    parser.add_argument('--output', '-o', help='输出分析结果路径 (默认自动生成)')
    parser.add_argument('--top-users', '-u', type=int, default=20, help='显示top N活跃用户')
    parser.add_argument('--top-words', '-w', type=int, default=50, help='显示top N高频词')
    args = parser.parse_args()

    print(f"[+] 加载数据: {args.input}")
    df = load_data(args.input)
    print(f"[+] 加载完成，共 {len(df)} 条消息")

    # 执行分析
    print("\n=== 基础统计 ===")
    stats = basic_stats(df)
    for k, v in stats.items():
        print(f"{k:20s}: {v}")

    print("\n=== 活跃用户 Top {} ===".format(args.top_users))
    top_users = top_active_users(df, args.top_users)
    for idx, row in top_users.iterrows():
        print(f"{row['count']:6d} - {row['sender_name']} ({row['sender_id']})")

    print("\n=== 小时分布（按北京时间） ===")
    hourly = hourly_distribution(df)
    if hourly:
        for hour in sorted(hourly.keys()):
            print(f"{hour:02d}:00 - {hourly[hour]:>5d} 条")

    print("\n=== 高频词 Top {} ===".format(args.top_words))
    top_words = get_top_words(df, top_n=args.top_words)
    for word, count in top_words:
        print(f"{count:4d} - {word}")

    # 保存结果
    if args.output is None:
        base = os.path.splitext(args.input)[0]
        output_path = f"{base}_analysis.txt"
    else:
        output_path = args.output

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("=== Telegram 聊天记录分析报告 ===\n\n")
        f.write("=== 基础统计 ===\n")
        for k, v in stats.items():
            f.write(f"{k:20s}: {v}\n")

        f.write(f"\n=== 活跃用户 Top {args.top_users} ===\n")
        for idx, row in top_users.iterrows():
            f.write(f"{row['count']:6d} - {row['sender_name']} ({row['sender_id']})\n")

        if hourly:
            f.write(f"\n=== 小时分布 ===\n")
            for hour in sorted(hourly.keys()):
                f.write(f"{hour:02d}:00 - {hourly[hour]:>5d}\n")

        f.write(f"\n=== 高频词 Top {args.top_words} ===\n")
        for word, count in top_words:
            f.write(f"{count:4d} - {word}\n")

        daily = daily_trend(df)
        if daily is not None and len(daily) > 1:
            f.write(f"\n=== 消息趋势 ===\n")
            f.write(f"统计天数: {len(daily)}\n")
            f.write(f"日均消息: {daily.mean():.1f}\n")
            f.write(f"最高日: {daily.max()} 条 ({daily.idxmax()})\n")

    print(f"\n[+] 分析结果已保存: {output_path}")

    # 输出日趋势简要总结
    daily = daily_trend(df)
    if daily is not None and len(daily) > 1:
        print(f"\n=== 消息趋势 ===")
        print(f"统计天数: {len(daily)}")
        print(f"日均消息: {daily.mean():.1f}")
        print(f"最高日: {daily.max()} 条 ({daily.idxmax()})")

if __name__ == '__main__':
    main()
