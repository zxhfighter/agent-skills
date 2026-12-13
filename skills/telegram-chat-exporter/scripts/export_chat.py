#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram 群聊聊天记录导出工具
使用 Telethon 调用 Telegram API 导出完整聊天记录到 JSON/CSV
支持按日期范围导出消息
"""

import os
import json
import argparse
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

import pandas as pd
from telethon.tl.types import User, Chat, Channel

from common import get_env_vars, create_telegram_client

async def export_chat(api_id: int, api_hash: str, target_chat: str, limit_messages: int, output_dir: str = 'output', start_datetime: Optional[datetime] = None, end_datetime: Optional[datetime] = None):
    """导出指定聊天的所有消息
    Args:
        start_datetime: 导出消息的起始时间（含），None 表示不限制
        end_datetime: 导出消息的结束时间（含），None 表示不限制
    """
    client = create_telegram_client(api_id, api_hash)

    await client.start()

    print(f"[+] 已连接，正在获取聊天: {target_chat}")
    try:
        try:
            entity = await client.get_entity(int(target_chat))
        except ValueError:
            entity = await client.get_entity(target_chat)
    except ValueError as e:
        print(f"[-] 找不到聊天 {target_chat}，请确认用户名/ID 是否正确: {e}")
        print(f"[-] 提示：如果你已经用 list_dialogs.py 确认了 ID，请确保 ID 完全一致")
        return None

    if isinstance(entity, User):
        chat_title = entity.first_name or str(entity.id)
    elif isinstance(entity, (Chat, Channel)):
        chat_title = entity.title or str(entity.id)
    else:
        chat_title = str(entity.id)

    print(f"[+] 开始导出聊天: {chat_title}")
    print(f"[+] 实体类型: {type(entity).__name__}")

    if start_datetime:
        print(f"[+] 起始时间: {start_datetime}")
    if end_datetime:
        print(f"[+] 结束时间: {end_datetime}")

    messages: List[Dict[str, Any]] = []
    count = 0
    total_count = 0

    kwargs = {'limit': limit_messages if limit_messages > 0 else None}
    if end_datetime:
        kwargs['offset_date'] = end_datetime

    async for message in client.iter_messages(entity, **kwargs):
        total_count += 1
        
        if message.date:
            msg_dt = message.date
            if start_datetime:
                if msg_dt.tzinfo and start_datetime.tzinfo is None:
                    start_cmp = start_datetime.replace(tzinfo=msg_dt.tzinfo)
                elif msg_dt.tzinfo is None and start_datetime.tzinfo:
                    start_cmp = msg_dt.replace(tzinfo=start_datetime.tzinfo)
                else:
                    start_cmp = start_datetime
                if msg_dt < start_cmp:
                    break
            
            if end_datetime:
                if msg_dt.tzinfo and end_datetime.tzinfo is None:
                    end_cmp = end_datetime.replace(tzinfo=msg_dt.tzinfo)
                elif msg_dt.tzinfo is None and end_datetime.tzinfo:
                    end_cmp = msg_dt.replace(tzinfo=end_datetime.tzinfo)
                else:
                    end_cmp = end_datetime
                if msg_dt > end_cmp:
                    continue
        
        sender_name = ''
        if message.sender:
            if isinstance(message.sender, User):
                sender_name = f"{message.sender.first_name or ''} {message.sender.last_name or ''}".strip()
            elif isinstance(message.sender, (Chat, Channel)):
                sender_name = message.sender.title or ''

        msg_dict = {
            'id': message.id,
            'date': message.date.isoformat() if message.date else None,
            'sender_id': message.sender_id,
            'sender_name': sender_name,
            'text': message.text,
            'has_media': message.media is not None,
            'reply_to_msg_id': message.reply_to.reply_to_msg_id if message.reply_to else None,
        }
        messages.append(msg_dict)

        if total_count % 500 == 0:
            print(f"[+] 已遍历 {total_count} 条消息，已筛选 {len(messages)} 条符合条件的消息...")

    print(f"[+] 导出完成，共 {len(messages)} 条符合条件的消息（总计遍历 {total_count} 条）")

    # 保存为 JSON
    safe_title = chat_title.replace('/', '_').replace('\\', '_')
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    json_filename = os.path.join(output_dir, f"{safe_title}_{timestamp}.json")
    csv_filename = os.path.join(output_dir, f"{safe_title}_{timestamp}.csv")

    with open(json_filename, 'w', encoding='utf-8') as f:
        json.dump(messages, f, ensure_ascii=False, indent=2)
    print(f"[+] JSON 已保存: {json_filename}")

    # 保存为 CSV
    df = pd.DataFrame(messages)
    df.to_csv(csv_filename, index=False, encoding='utf-8')
    print(f"[+] CSV 已保存: {csv_filename}")

    # 保存精简版 TXT（[sender_name]text 格式，便于 LLM 分析）
    txt_filename = os.path.join(output_dir, f"{safe_title}_{timestamp}.txt")
    with open(txt_filename, 'w', encoding='utf-8') as f:
        for msg in messages:
            text = msg.get('text')
            if not text or not text.strip():
                continue
            sender = msg.get('sender_name') or f"User:{msg.get('sender_id', '?')}"
            f.write(f"[{sender}]{text}\n")
    print(f"[+] TXT 已保存: {txt_filename}")

    await client.disconnect()
    return {
        'messages': messages,
        'json_path': json_filename,
        'csv_path': csv_filename,
        'txt_path': txt_filename,
        'chat_title': chat_title,
        'timestamp': timestamp,
    }

def parse_date_range(date_arg: str) -> tuple[Optional[datetime], Optional[datetime]]:
    """解析日期范围参数
    支持格式:
    - 单个日期: 2026-04-17 -> 导出当天 00:00:00 到 23:59:59（或当前时间）
    - 日期+时间: 2026-04-17 10:00:00 -> 导出从该时刻开始的消息
    - 日期范围: 2026-04-17,2026-04-18 -> 导出从 2026-04-17 00:00:00 到 2026-04-18 23:59:59
    """
    if not date_arg:
        return None, None
    
    parts = date_arg.split(',')
    if len(parts) == 1:
        target_date_str = parts[0].strip()
        try:
            target_date = datetime.strptime(target_date_str, '%Y-%m-%d')
        except ValueError:
            try:
                target_date = datetime.strptime(target_date_str, '%Y-%m-%d %H:%M:%S')
                return target_date, None
            except ValueError:
                print(f"[-] 日期格式错误: {target_date_str}，请使用 YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS")
                return None, None
        
        now = datetime.now()
        is_today = target_date.date() == now.date()
        
        start_dt = target_date.replace(hour=0, minute=0, second=0)
        if is_today:
            end_dt = now
        else:
            end_dt = target_date.replace(hour=23, minute=59, second=59)
        
        return start_dt, end_dt
    
    elif len(parts) == 2:
        start_str, end_str = parts[0].strip(), parts[1].strip()
        try:
            start_dt = datetime.strptime(start_str, '%Y-%m-%d').replace(hour=0, minute=0, second=0)
        except ValueError:
            try:
                start_dt = datetime.strptime(start_str, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                print(f"[-] 开始日期格式错误: {start_str}")
                return None, None
        
        try:
            end_dt = datetime.strptime(end_str, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
        except ValueError:
            try:
                end_dt = datetime.strptime(end_str, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                print(f"[-] 结束日期格式错误: {end_str}")
                return None, None
        
        return start_dt, end_dt
    
    else:
        print(f"[-] 日期范围格式错误，请使用: 日期 或 日期,日期")
        return None, None

def main():
    parser = argparse.ArgumentParser(description='Telegram 聊天记录导出工具')
    parser.add_argument('--chat', '-c', help='目标聊天 (@username / ID / invite link)')
    parser.add_argument('--limit', '-l', type=int, default=0, help='限制导出消息数量，0 表示全部')
    parser.add_argument('--date', '-d', help='导出指定日期的消息，支持: 2026-04-17（当天）或 2026-04-17,2026-04-18（范围）')
    parser.add_argument('--output-dir', '-o', default='output', help='导出文件的输出目录（默认: output）')
    args = parser.parse_args()

    api_id, api_hash, env_target_chat, env_limit = get_env_vars()

    target_chat = args.chat or env_target_chat
    limit_messages = args.limit if args.limit > 0 else env_limit
    output_dir = args.output_dir
    
    start_datetime, end_datetime = parse_date_range(args.date)

    if not api_id or not api_hash:
        print("[-] 请在 .env 文件中配置 API_ID 和 API_HASH")
        print("[-] 获取地址: https://my.telegram.org/apps")
        exit(1)

    if not target_chat:
        print("[-] 请配置 TARGET_CHAT 或使用 --chat 参数指定目标聊天")
        exit(1)

    # 创建输出目录
    if not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
        print(f"[+] 创建输出目录: {output_dir}")

    result = asyncio.run(export_chat(api_id, api_hash, target_chat, limit_messages, output_dir=output_dir, start_datetime=start_datetime, end_datetime=end_datetime))
    if result:
        print(f"\n=== 导出总结 ===")
        print(f"聊天: {result['chat_title']}")
        print(f"消息总数: {len(result['messages'])}")
        print(f"JSON: {result['json_path']}")
        print(f"CSV: {result['csv_path']}")

if __name__ == '__main__':
    main()
