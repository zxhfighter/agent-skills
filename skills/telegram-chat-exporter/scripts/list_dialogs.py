#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
列出最近对话框，帮助找到正确的聊天 ID
Usage: python list_dialogs.py
"""

import asyncio

from common import get_env_vars, create_telegram_client


def main():
    api_id, api_hash, _, _ = get_env_vars()
    client = create_telegram_client(api_id, api_hash)

    async def list_dialogs():
        await client.start()
        print("\n[+] 登录成功！最近 50 个对话框:\n")
        print(f"{'ID':<20} {'Type':<10} {'Name'}")
        print("-" * 80)
        
        count = 0
        async for dialog in client.iter_dialogs(limit=50):
            entity = dialog.entity
            dtype = type(entity).__name__
            name = dialog.name
            dialog_id = dialog.id
            print(f"{dialog_id:<20} {dtype:<10} {name}")
            count += 1

        print(f"\n[+] 一共列出 {count} 个对话框")
        print("\n[+] 找到你要导出的群组，把 ID 复制出来，更新到 .env 的 TARGET_CHAT 即可")
        print("[+] 格式示例: TARGET_CHAT=-123456789")

        await client.disconnect()

    asyncio.run(list_dialogs())

if __name__ == '__main__':
    main()
