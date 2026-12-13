#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSV 精简工具
将导出的 CSV 转换为精简的 [sender_name]text 格式 TXT 文件。
用于已导出的 CSV 文件，新导出会自动生成 TXT。
"""

import os
import csv
import argparse


def simplify_csv(input_path: str, output_path: str = None):
    """将 CSV 转换为精简 TXT"""
    if output_path is None:
        base = os.path.splitext(input_path)[0]
        output_path = f"{base}.txt"

    count = 0
    skipped = 0

    with open(input_path, 'r', encoding='utf-8') as fin, \
         open(output_path, 'w', encoding='utf-8') as fout:
        reader = csv.DictReader(fin)
        for row in reader:
            text = row.get('text', '').strip()
            if not text:
                skipped += 1
                continue
            sender = row.get('sender_name', '').strip() or f"User:{row.get('sender_id', '?')}"
            fout.write(f"[{sender}]{text}\n")
            count += 1

    print(f"[+] 精简完成: {count} 条有效消息，跳过 {skipped} 条空消息")
    print(f"[+] 已保存: {output_path}")


def main():
    parser = argparse.ArgumentParser(description='CSV 精简为 [sender]text 格式')
    parser.add_argument('input', help='输入 CSV 文件')
    parser.add_argument('--output', '-o', help='输出 TXT 路径（默认同名 .txt）')
    args = parser.parse_args()
    simplify_csv(args.input, args.output)


if __name__ == '__main__':
    main()
