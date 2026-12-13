#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
共享工具模块
- 代理配置
- Telegram 客户端工厂
- .env 加载
"""

import os
from typing import Optional, Tuple

from dotenv import load_dotenv
from telethon import TelegramClient


def get_env_vars() -> Tuple[int, str, str, int]:
    """从环境变量加载配置"""
    load_dotenv()
    api_id = int(os.getenv('API_ID', '0'))
    api_hash = os.getenv('API_HASH', '')
    target_chat = os.getenv('TARGET_CHAT', '')
    limit_messages = int(os.getenv('LIMIT_MESSAGES', '0'))
    return api_id, api_hash, target_chat, limit_messages


def get_proxy_config() -> Optional[tuple]:
    """从环境变量获取代理配置，返回 telethon 格式的 proxy tuple 或 None"""
    socks_proxy = os.environ.get('socks5_proxy') or os.environ.get('SOCKS5_PROXY')
    http_proxy = os.environ.get('http_proxy') or os.environ.get('HTTP_PROXY')
    https_proxy = os.environ.get('https_proxy') or os.environ.get('HTTPS_PROXY')

    if socks_proxy:
        from urllib.parse import urlparse
        parsed = urlparse(socks_proxy)
        print(f"[+] 使用 SOCKS5 代理: {parsed.hostname}:{parsed.port}")
        return ('socks5', parsed.hostname, parsed.port)

    if http_proxy or https_proxy:
        from urllib.parse import urlparse
        parsed = urlparse(https_proxy or http_proxy)
        print(f"[+] 使用 HTTP 代理转换为 SOCKS5: {parsed.hostname}:{parsed.port}")
        return ('socks5', parsed.hostname, parsed.port)

    return None


def create_telegram_client(api_id: int, api_hash: str, session_name: str = 'telegram_export_session') -> TelegramClient:
    """创建 Telegram 客户端，自动配置代理"""
    proxy = get_proxy_config()
    return TelegramClient(session_name, api_id, api_hash, proxy=proxy)
