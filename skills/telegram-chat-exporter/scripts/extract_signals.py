#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
投资信号结构化提取工具
从 LLM 分析结果（Markdown）中提取结构化的投资信号，输出为 JSON。
支持两种模式：
1. 自动模式：调用 LLM 将分析报告转为结构化 JSON
2. 基于规则：用正则从 Markdown 中提取 ticker 和价位
"""

import os
import json
import re
import argparse
import subprocess
import tempfile
from datetime import datetime
from typing import List, Dict, Any, Optional


# ============================================================
# Ticker 识别（基于规则的辅助提取）
# ============================================================

# A 股代码模式
A_SHARE_PATTERNS = [
    r'\b(SH|sz|sh|SZ)?[（(]?([036]\d{5})[)）]?\b',        # 600xxx, 000xxx, 300xxx
    r'\b(SH|SZ|sh|sz)\.?(\d{6})\b',                         # SH.600000, SZ000001
]

# 美股代码模式
US_STOCK_PATTERNS = [
    r'\$([A-Z]{1,5})\b',                                     # $AAPL, $TSLA
    r'\b([A-Z]{2,5})\s*(?:股票|股价|涨|跌|买|卖|看多|看空)',   # AAPL 涨, TSLA 看多
]

# 加密货币模式
CRYPTO_PATTERNS = [
    r'\$?(BTC|ETH|SOL|BNB|XRP|ADA|DOGE|DOT|AVAX|MATIC|LINK|UNI|AAVE|ARB|OP)\b',
    r'\b(比特币|以太坊|以太|索拉纳|狗狗币)\b',
]

# 价位模式
PRICE_PATTERNS = [
    r'(\d+\.?\d*)\s*(?:美元|刀|u|U|USD)',                    # xx美元
    r'(?:目标|target|止损|stop|买入|entry|加仓)\s*[:：]?\s*(\d+\.?\d*)',
    r'(\d+\.?\d*)\s*(?:元|块|rmb|RMB|CNY)',                  # xx元
]


def extract_tickers_by_rules(text: str) -> Dict[str, List[str]]:
    """用正则从文本中提取标的代码"""
    result = {
        'a_shares': [],
        'us_stocks': [],
        'crypto': [],
    }

    for pattern in A_SHARE_PATTERNS:
        matches = re.findall(pattern, text)
        for m in matches:
            code = m[1] if isinstance(m, tuple) else m
            if code and code not in result['a_shares']:
                result['a_shares'].append(code)

    for pattern in US_STOCK_PATTERNS:
        matches = re.findall(pattern, text)
        for m in matches:
            ticker = m if isinstance(m, str) else m[0]
            # 过滤常见非股票词
            skip_words = {'THE', 'AND', 'FOR', 'NOT', 'BUT', 'ALL', 'ARE', 'WAS',
                          'HAS', 'HAD', 'CAN', 'USD', 'CNY', 'RMB', 'ETF', 'IPO',
                          'CEO', 'CFO', 'API', 'LLM', 'AI'}
            if ticker and ticker not in skip_words and ticker not in result['us_stocks']:
                result['us_stocks'].append(ticker)

    for pattern in CRYPTO_PATTERNS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for m in matches:
            name = m.upper() if len(m) <= 5 else m
            if name not in result['crypto']:
                result['crypto'].append(name)

    return result


def extract_price_levels(text: str) -> List[Dict[str, str]]:
    """从文本中提取价位信息"""
    levels = []
    lines = text.split('\n')
    for line in lines:
        line_lower = line.lower()
        for keyword, level_type in [
            ('买入', 'entry'), ('entry', 'entry'), ('加仓', 'entry'), ('建仓', 'entry'),
            ('目标', 'target'), ('target', 'target'), ('止盈', 'target'),
            ('止损', 'stop_loss'), ('stop', 'stop_loss'), ('止损位', 'stop_loss'),
        ]:
            if keyword in line_lower:
                prices = re.findall(r'(\d+\.?\d*)', line)
                for p in prices:
                    val = float(p)
                    if val > 0.01:  # 过滤掉太小的数字
                        levels.append({
                            'type': level_type,
                            'price': p,
                            'context': line.strip()[:100],
                        })
    return levels


# ============================================================
# LLM 结构化提取
# ============================================================

EXTRACT_PROMPT = """你是一个数据结构化专家。请从以下投资分析报告中提取结构化的投资信号，以 JSON 格式输出。

请严格按照以下 JSON 格式输出（不要添加 markdown 代码块标记，直接输出 JSON）：

{{
    "signals": [
        {{
            "ticker": "标的代码（如 AAPL、600519、BTC）",
            "name": "标的名称（如 苹果、贵州茅台、比特币）",
            "asset_type": "stock_us / stock_a / crypto / etf / futures / other",
            "sentiment": "bullish / bearish / neutral / mixed",
            "sentiment_score": 0,
            "discussion_heat": "high / medium / low",
            "key_levels": {{
                "entry": ["建议买入价位"],
                "target": ["目标价位"],
                "stop_loss": ["止损价位"]
            }},
            "bull_case": "看多理由摘要",
            "bear_case": "看空理由摘要",
            "key_opinions": [
                {{
                    "user": "发言者",
                    "view": "观点摘要",
                    "stance": "bullish / bearish / neutral"
                }}
            ],
            "catalysts": ["催化剂/事件驱动"]
        }}
    ],
    "macro_themes": [
        {{
            "theme": "宏观主题",
            "impact": "对市场的影响描述",
            "sentiment": "positive / negative / neutral"
        }}
    ],
    "top_contributors": [
        {{
            "name": "用户名",
            "quality": "high / medium / low",
            "focus_areas": ["关注领域"]
        }}
    ],
    "resources": [
        {{
            "type": "研报 / 文章 / 工具 / 链接",
            "title": "标题或描述",
            "url": "链接（如有）",
            "recommended_by": "推荐者"
        }}
    ]
}}

注意：
- sentiment_score 范围 -5（极度看空）到 +5（极度看多），0 为中性
- 如果某项信息不存在，用空数组 [] 或空字符串 ""
- 只提取报告中明确提到的信息，不要编造

---

以下是需要解析的投资分析报告：

{report_content}
"""


def extract_signals_with_llm(report_content: str, tool: str = 'api', model: Optional[str] = None) -> Optional[Dict]:
    """调用 LLM 将分析报告转为结构化 JSON"""
    prompt = EXTRACT_PROMPT.format(report_content=report_content)

    try:
        from llm_analyze import call_llm
    except ImportError:
        print("[-] 无法导入 llm_analyze.py，请确保它在同一目录下")
        return None

    tool_label = 'OpenRouter API' if tool == 'api' else tool
    print(f"[+] 调用 {tool_label} 提取结构化信号...")
    output = call_llm(prompt, tool=tool, model=model)

    if not output:
        print(f"[-] {tool_label} 提取失败")
        return None

    # 尝试从输出中提取 JSON
    return parse_json_from_llm_output(output)


def parse_json_from_llm_output(text: str) -> Optional[Dict]:
    """从 LLM 输出中提取 JSON，处理可能的 markdown 代码块包装"""
    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试从 ```json ... ``` 中提取
    json_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except json.JSONDecodeError:
            pass

    # 尝试找到第一个 { 和最后一个 }
    first_brace = text.find('{')
    last_brace = text.rfind('}')
    if first_brace != -1 and last_brace != -1:
        try:
            return json.loads(text[first_brace:last_brace + 1])
        except json.JSONDecodeError:
            pass

    print("[-] 无法从 LLM 输出中解析 JSON")
    return None


# ============================================================
# 标的代码归一化（跨通道去重的基础）
# ============================================================

_CRYPTO_ALIASES = {
    '比特币': 'BTC', '以太坊': 'ETH', '以太': 'ETH',
    '索拉纳': 'SOL', '狗狗币': 'DOGE',
}


def normalize_ticker_key(raw: Any) -> str:
    """把各种写法的标的代码归一化成同一个 key，用于跨通道去重。

    600026 / 600026.SH / SH600026 / sh.600026  ->  CN600026
    000400.SZ / SZ000400 / 000400              ->  CN000400
    01138.HK / HK01138 / 01138                 ->  HK01138
    $AAPL / AAPL.US / NASDAQ:AAPL / AAPL       ->  US:AAPL
    比特币 / BTC                                ->  CRYPTO:BTC
    复合写法 "600026.SH / 01138.HK"、"600026.SH（中远海能）" 取第一个主标的；
    无法识别的文本（如中文名）原样大写返回。
    """
    if raw is None:
        return ''
    t = str(raw).strip()
    if not t or t.upper() in {'?', 'N/A', 'NA', 'NONE', '-'}:
        return ''
    # 复合标的 / 带括号注释
    t = re.split(r'[／/,、|;；]|或|\s{2,}', t)[0]
    t = t.split('（')[0].split('(')[0]
    t = re.sub(r'^[\$＄]', '', t.strip()).strip()
    if not t:
        return ''
    u = t.upper()
    if u in _CRYPTO_ALIASES:
        return 'CRYPTO:' + _CRYPTO_ALIASES[u]

    # 前缀式：SH600026 / SZ.000400 / HK01138 / NASDAQ:AAPL
    m = re.fullmatch(r'(SH|SZ|SS|BJ|HK)[.\-:]?(\d{4,6})', u)
    if m:
        prefix, code = m.group(1), m.group(2)
        code = code.zfill(5 if prefix == 'HK' else 6)
        return ('HK' + code) if prefix == 'HK' else ('CN' + code)
    m = re.fullmatch(r'(NASDAQ|NYSE|AMEX|US|OTC)[.\-:]([A-Z][A-Z0-9.\-]{0,5})', u)
    if m:
        return 'US:' + m.group(2)

    # 后缀式：600026.SH / 01138.HK / AAPL.US / AAPL.O
    m = re.fullmatch(r'(\d{4,6})[.\-:](SH|SZ|SS|BJ|HK)', u)
    if m:
        code, suffix = m.group(1), m.group(2)
        code = code.zfill(5 if suffix == 'HK' else 6)
        return ('HK' + code) if suffix == 'HK' else ('CN' + code)
    m = re.fullmatch(r'([A-Z][A-Z0-9.\-]{0,5})[.\-:](US|O|N|NASDAQ|NYSE)', u)
    if m:
        return 'US:' + m.group(1)

    # 裸代码
    if re.fullmatch(r'\d{6}', u):
        return 'CN' + u
    if re.fullmatch(r'\d{5}', u):
        return 'HK' + u

    # 纯字母/字母数字 → 美股或加密货币
    if re.fullmatch(r'[A-Z][A-Z0-9\-]{0,5}', u):
        if u in _CRYPTO_ALIASES.values():
            return 'CRYPTO:' + u
        return 'US:' + u

    return u


# ============================================================
# 合并规则提取 + LLM 提取
# ============================================================

def merge_signals(llm_signals: Optional[Dict], rule_tickers: Dict, rule_levels: List) -> Dict:
    """合并 LLM 提取和规则提取的结果。

    去重按 normalize_ticker_key 归一化后的 key 比较：LLM 写 "600026.SH"、规则写
    "600026" 是同一标的，规则通道不再重复追加为 ❓未知/评分+0 的裸 ticker
    （2026-10-04 修复简报重复项的根因）。
    """
    if llm_signals is None:
        llm_signals = {'signals': [], 'macro_themes': [], 'top_contributors': [], 'resources': []}

    # 确保基本结构存在
    for key in ['signals', 'macro_themes', 'top_contributors', 'resources']:
        if key not in llm_signals:
            llm_signals[key] = []

    # 1) LLM 信号内部先去重：同一标的只保留先出现的那条（信息通常更全）
    deduped: List[Dict] = []
    existing_keys = set()
    llm_duplicates = 0
    for s in llm_signals['signals']:
        key = normalize_ticker_key(s.get('ticker', ''))
        if key and key in existing_keys:
            llm_duplicates += 1
            continue
        if key:
            existing_keys.add(key)
        deduped.append(s)
    llm_signals['signals'] = deduped

    # 2) 规则通道只补 LLM 漏掉的标的
    asset_type_map = {
        'a_shares': 'stock_a',
        'us_stocks': 'stock_us',
        'crypto': 'crypto',
    }
    rule_added = 0
    rule_deduped = 0
    seen_rule_keys = set()
    for market, tickers in rule_tickers.items():
        for ticker in tickers:
            key = normalize_ticker_key(ticker)
            if key and (key in existing_keys or key in seen_rule_keys):
                rule_deduped += 1
                continue
            if key:
                seen_rule_keys.add(key)
                existing_keys.add(key)
            rule_added += 1
            llm_signals['signals'].append({
                'ticker': ticker,
                'name': '',
                'asset_type': asset_type_map.get(market, 'other'),
                'sentiment': 'unknown',
                'sentiment_score': 0,
                'discussion_heat': 'low',
                'key_levels': {'entry': [], 'target': [], 'stop_loss': []},
                'bull_case': '',
                'bear_case': '',
                'key_opinions': [],
                'catalysts': [],
                '_source': 'rule_extracted',
            })

    # 添加元数据
    llm_signals['_metadata'] = {
        'extracted_at': datetime.now().isoformat(),
        'rule_tickers_found': {k: len(v) for k, v in rule_tickers.items()},
        'rule_price_levels_found': len(rule_levels),
        'total_signals': len(llm_signals['signals']),
        'deduped': {
            'llm_internal': llm_duplicates,
            'rule_merged_into_llm': rule_deduped,
            'rule_appended': rule_added,
        },
    }

    return llm_signals


# ============================================================
# 主流程
# ============================================================

def main():
    parser = argparse.ArgumentParser(description='从投资分析报告中提取结构化信号')
    parser.add_argument('input', help='输入文件路径（LLM 分析报告 .md）')
    parser.add_argument('--output', '-o', help='输出 JSON 文件路径')
    parser.add_argument('--tool', '-t', choices=['auto', 'gemini-api', 'api', 'gemini', 'opencode'], default='auto',
                        help='LLM 调用方式: auto（Gemini API CLI 主、DeepSeek 兜底，默认）/ gemini-api / api（仅 DeepSeek）/ gemini / opencode')
    parser.add_argument('--model', '-m', help='覆盖 Gemini API CLI 模型（auto 模式不影响 DeepSeek 兜底模型）')
    parser.add_argument('--rules-only', action='store_true',
                        help='只用规则提取，不调用 LLM')
    args = parser.parse_args()

    # 读取报告
    print(f"[+] 读取分析报告: {args.input}")
    with open(args.input, 'r', encoding='utf-8') as f:
        report_content = f.read()
    print(f"[+] 报告长度: {len(report_content)} 字符")

    # 规则提取
    print("[+] 规则提取 ticker 和价位...")
    rule_tickers = extract_tickers_by_rules(report_content)
    rule_levels = extract_price_levels(report_content)

    ticker_summary = {k: v for k, v in rule_tickers.items() if v}
    if ticker_summary:
        print(f"[+] 规则发现的标的: {ticker_summary}")
    if rule_levels:
        print(f"[+] 规则发现的价位: {len(rule_levels)} 个")

    # LLM 提取
    llm_signals = None
    if not args.rules_only:
        llm_signals = extract_signals_with_llm(report_content, tool=args.tool, model=args.model)
        if llm_signals:
            print(f"[+] LLM 提取到 {len(llm_signals.get('signals', []))} 个投资信号")
        else:
            print("[-] LLM 提取失败，仅使用规则提取结果")

    # 合并结果
    merged = merge_signals(llm_signals, rule_tickers, rule_levels)

    # 输出路径
    if args.output is None:
        base = os.path.splitext(args.input)[0]
        output_path = f"{base}_signals.json"
    else:
        output_path = args.output

    # 保存
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
    print(f"\n[+] 结构化信号已保存: {output_path}")
    print(f"[+] 信号总数: {len(merged['signals'])}")

    # 打印简要摘要
    if merged['signals']:
        print(f"\n{'='*60}")
        print("📊 信号摘要")
        print(f"{'='*60}")
        for s in merged['signals']:
            sentiment_icon = {
                'bullish': '🟢', 'bearish': '🔴', 'neutral': '⚪', 'mixed': '🟡'
            }.get(s.get('sentiment', ''), '❓')
            ticker = s.get('ticker', '?')
            name = s.get('name', '')
            heat = s.get('discussion_heat', '')
            label = f"{ticker} ({name})" if name else ticker
            print(f"  {sentiment_icon} {label:20s} | 热度: {heat:6s} | 评分: {s.get('sentiment_score', 0):+.0f}")


if __name__ == '__main__':
    main()
