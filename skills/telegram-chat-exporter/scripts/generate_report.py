#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
投资简报生成器
将结构化投资信号 JSON 渲染为可读的 Markdown 投资简报。
"""

import os
import json
import argparse
from datetime import datetime
from typing import Dict, List, Any


# ============================================================
# 渲染组件
# ============================================================

SENTIMENT_ICONS = {
    'bullish': '🟢',
    'bearish': '🔴',
    'neutral': '⚪',
    'mixed': '🟡',
    'unknown': '❓',
}

SENTIMENT_LABELS = {
    'bullish': '看多',
    'bearish': '看空',
    'neutral': '中性',
    'mixed': '分歧',
    'unknown': '未知',
}

ASSET_TYPE_LABELS = {
    'stock_us': '🇺🇸 美股',
    'stock_a': '🇨🇳 A股',
    'crypto': '₿ 加密货币',
    'etf': '📦 ETF',
    'futures': '📈 期货',
    'other': '📌 其他',
}


def render_sentiment_bar(score: float) -> str:
    """渲染情绪评分条 (-5 ~ +5)"""
    score = max(-5, min(5, score))
    total_width = 20
    center = total_width // 2
    filled = int(abs(score) / 5 * center)

    if score >= 0:
        bar = '░' * center + '█' * filled + '░' * (center - filled)
    else:
        bar = '░' * (center - filled) + '█' * filled + '░' * center

    return f"`{bar}` ({score:+.1f})"


def render_signal_table(signals: List[Dict]) -> str:
    """渲染标的汇总表"""
    if not signals:
        return "*暂无投资信号*\n"

    lines = []
    lines.append("| 标的 | 类型 | 多空 | 评分 | 热度 | 关键价位 |")
    lines.append("|------|------|------|------|------|---------|")

    for s in signals:
        ticker = s.get('ticker', '?')
        name = s.get('name', '')
        label = f"**{ticker}** {name}" if name else f"**{ticker}**"

        asset_type = ASSET_TYPE_LABELS.get(s.get('asset_type', ''), '📌')
        sentiment = s.get('sentiment', 'unknown')
        icon = SENTIMENT_ICONS.get(sentiment, '❓')
        sent_label = SENTIMENT_LABELS.get(sentiment, '未知')
        score = s.get('sentiment_score', 0)
        heat = s.get('discussion_heat', '-')

        # 关键价位
        levels = s.get('key_levels', {})
        price_parts = []
        if levels.get('entry'):
            price_parts.append(f"入: {', '.join(str(p) for p in levels['entry'])}")
        if levels.get('target'):
            price_parts.append(f"目: {', '.join(str(p) for p in levels['target'])}")
        if levels.get('stop_loss'):
            price_parts.append(f"止: {', '.join(str(p) for p in levels['stop_loss'])}")
        price_str = ' / '.join(price_parts) if price_parts else '-'

        lines.append(f"| {label} | {asset_type} | {icon} {sent_label} | {score:+.0f} | {heat} | {price_str} |")

    return '\n'.join(lines) + '\n'


def render_signal_detail(signal: Dict) -> str:
    """渲染单个标的的详细分析"""
    ticker = signal.get('ticker', '?')
    name = signal.get('name', '')
    sentiment = signal.get('sentiment', 'unknown')
    icon = SENTIMENT_ICONS.get(sentiment, '❓')
    score = signal.get('sentiment_score', 0)
    title = f"{ticker} ({name})" if name else ticker

    lines = [f"### {icon} {title}\n"]

    # 情绪条
    lines.append(f"**情绪评分**: {render_sentiment_bar(score)}\n")

    # 多空逻辑
    bull = signal.get('bull_case', '')
    bear = signal.get('bear_case', '')
    if bull:
        lines.append(f"**看多逻辑**: {bull}\n")
    if bear:
        lines.append(f"**看空逻辑**: {bear}\n")

    # 关键价位
    levels = signal.get('key_levels', {})
    has_levels = any(levels.get(k) for k in ['entry', 'target', 'stop_loss'])
    if has_levels:
        lines.append("**关键价位**:\n")
        if levels.get('entry'):
            lines.append(f"- 🟢 买入: {', '.join(str(p) for p in levels['entry'])}")
        if levels.get('target'):
            lines.append(f"- 🎯 目标: {', '.join(str(p) for p in levels['target'])}")
        if levels.get('stop_loss'):
            lines.append(f"- 🛑 止损: {', '.join(str(p) for p in levels['stop_loss'])}")
        lines.append("")

    # KOL 观点
    opinions = signal.get('key_opinions', [])
    if opinions:
        lines.append("**关键观点**:\n")
        for op in opinions:
            user = op.get('user', '匿名')
            view = op.get('view', '')
            stance = op.get('stance', '')
            stance_icon = SENTIMENT_ICONS.get(stance, '')
            lines.append(f"- {stance_icon} **{user}**: {view}")
        lines.append("")

    # 催化剂
    catalysts = signal.get('catalysts', [])
    if catalysts:
        lines.append("**催化剂**: " + "、".join(catalysts) + "\n")

    return '\n'.join(lines)


def render_macro_themes(themes: List[Dict]) -> str:
    """渲染宏观主题"""
    if not themes:
        return "*本次报告未涉及宏观主题*\n"

    lines = []
    for t in themes:
        theme = t.get('theme', '')
        impact = t.get('impact', '')
        sentiment = t.get('sentiment', 'neutral')
        icon = {'positive': '📈', 'negative': '📉', 'neutral': '➡️'}.get(sentiment, '➡️')
        lines.append(f"- {icon} **{theme}**: {impact}")

    return '\n'.join(lines) + '\n'


def render_contributors(contributors: List[Dict]) -> str:
    """渲染高价值发言者"""
    if not contributors:
        return "*暂无数据*\n"

    lines = []
    quality_icons = {'high': '⭐⭐⭐', 'medium': '⭐⭐', 'low': '⭐'}
    for c in contributors:
        name = c.get('name', '匿名')
        quality = quality_icons.get(c.get('quality', ''), '⭐')
        areas = c.get('focus_areas', [])
        areas_str = '、'.join(areas) if areas else '-'
        lines.append(f"| {name} | {quality} | {areas_str} |")

    header = "| 用户 | 质量 | 关注领域 |\n|------|------|---------|"
    return header + '\n' + '\n'.join(lines) + '\n'


def render_resources(resources: List[Dict]) -> str:
    """渲染资源列表"""
    if not resources:
        return "*暂无推荐资源*\n"

    lines = []
    for r in resources:
        rtype = r.get('type', '')
        title = r.get('title', '')
        url = r.get('url', '')
        by = r.get('recommended_by', '')

        if url:
            lines.append(f"- [{title}]({url}) ({rtype}, 推荐: {by})")
        else:
            lines.append(f"- {title} ({rtype}, 推荐: {by})")

    return '\n'.join(lines) + '\n'


# ============================================================
# 生成完整报告
# ============================================================

def generate_report(data: Dict) -> str:
    """将结构化信号渲染为完整的 Markdown 投资简报"""
    signals = data.get('signals', [])
    metadata = data.get('_metadata', {})

    # 分类
    bullish = [s for s in signals if s.get('sentiment') == 'bullish']
    bearish = [s for s in signals if s.get('sentiment') == 'bearish']
    high_heat = [s for s in signals if s.get('discussion_heat') == 'high']

    # 按评分排序
    sorted_signals = sorted(signals, key=lambda x: x.get('sentiment_score', 0), reverse=True)

    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    extracted = metadata.get('extracted_at', now)[:16]

    report = []

    # Header
    report.append(f"# 📊 Telegram 群聊投资信号简报\n")
    report.append(f"> 生成时间: {now}")
    report.append(f"> 信号提取时间: {extracted}")
    report.append(f"> 投资信号数: {len(signals)} | 看多: {len(bullish)} | 看空: {len(bearish)} | 高热度: {len(high_heat)}")
    report.append("")

    # 快速概览
    report.append("---\n")
    report.append("## 一、标的汇总\n")
    report.append(render_signal_table(sorted_signals))

    # 详细分析（只展示高热度或评分绝对值 >= 2 的）
    notable = [s for s in sorted_signals
               if s.get('discussion_heat') == 'high' or abs(s.get('sentiment_score', 0)) >= 2]
    if not notable:
        notable = sorted_signals[:5]  # fallback: 展示前5个

    if notable:
        report.append("\n---\n")
        report.append("## 二、重点标的详情\n")
        for s in notable:
            report.append(render_signal_detail(s))

    # 宏观主题
    report.append("\n---\n")
    report.append("## 三、宏观环境\n")
    report.append(render_macro_themes(data.get('macro_themes', [])))

    # 高价值发言者
    contributors = data.get('top_contributors', [])
    if contributors:
        report.append("\n---\n")
        report.append("## 四、高价值信息源\n")
        report.append(render_contributors(contributors))

    # 资源
    resources = data.get('resources', [])
    if resources:
        report.append("\n---\n")
        report.append("## 五、推荐资源\n")
        report.append(render_resources(resources))

    # 风险提示
    report.append("\n---\n")
    report.append("## ⚠️ 风险提示\n")
    report.append("> 本报告基于 Telegram 群聊讨论内容自动生成，仅供参考。")
    report.append("> 群聊观点不构成投资建议，投资有风险，入市需谨慎。\n")

    if bearish:
        report.append("**看空信号汇总**:\n")
        for s in bearish:
            bear_case = s.get('bear_case', '未说明')
            report.append(f"- 🔴 **{s.get('ticker', '?')}**: {bear_case}")
        report.append("")

    return '\n'.join(report)


# ============================================================
# 主流程
# ============================================================

def main():
    parser = argparse.ArgumentParser(description='将结构化信号渲染为投资简报')
    parser.add_argument('input', help='输入文件（extract_signals 输出的 .json）')
    parser.add_argument('--output', '-o', help='输出 Markdown 路径')
    args = parser.parse_args()

    print(f"[+] 读取信号数据: {args.input}")
    with open(args.input, 'r', encoding='utf-8') as f:
        data = json.load(f)

    signal_count = len(data.get('signals', []))
    print(f"[+] 共 {signal_count} 个投资信号")

    # 生成报告
    report = generate_report(data)

    # 输出路径
    if args.output is None:
        base = os.path.splitext(args.input)[0]
        # _signals.json → _briefing.md
        if base.endswith('_signals'):
            base = base[:-len('_signals')]
        output_path = f"{base}_briefing.md"
    else:
        output_path = args.output

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(report)

    print(f"[+] 投资简报已保存: {output_path}")
    print(f"[+] 报告长度: {len(report)} 字符")


if __name__ == '__main__':
    main()
