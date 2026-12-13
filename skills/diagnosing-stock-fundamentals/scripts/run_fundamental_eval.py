#!/usr/bin/env python3
"""
基本面诊断入口与端到端集成评测脚本 - run_fundamental_eval.py
"""

import os
import sys
import argparse
import asyncio
import json
import logging
from typing import Optional

# 确保能导入 scripts 下的各模块
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from scripts.fetch_financials import FundamentalFetcher
from scripts.diagnose_engine import FundamentalDiagnoseEngine
from scripts.generate_card import FundamentalCardGenerator

logger = logging.getLogger("run_fundamental_eval")
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

async def run_diagnose_workflow(
    symbol: str,
    market: str = "AUTO",
    screenshot: bool = True,
    json_only: bool = False,
    output_dir: Optional[str] = None
):
    """基本面多维诊断与可视化双通道生成工作流"""
    
    # 1. 抓取个股核心基本面指标与信披数据
    fetcher = FundamentalFetcher(output_dir=output_dir)
    try:
        raw_data = await fetcher.get_fundamental_data(
            symbol=symbol,
            market=market,
            screenshot=screenshot,
            use_cache=False # 评测执行一律刷新以保真
        )
    except Exception as e:
        logger.error(f"拉取基本面原始数据异常: {e}")
        sys.exit(1)
        
    # 2. 执行规则引擎判定与合规立案排雷
    try:
        report = FundamentalDiagnoseEngine.diagnose(raw_data)
    except Exception as e:
        logger.error(f"运行规则判定引擎异常: {e}")
        sys.exit(1)
        
    # 3. 输出渠道 A：如果指定 --json-only，打印纯 JSON 并直接返回
    if json_only:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
        
    # 4. 输出渠道 B：Rich Terminal 彩色体检卡片打印
    generator = FundamentalCardGenerator()
    generator.generate_terminal_card(report)
    
    # 5. 输出渠道 C：渲染并输出磨砂玻璃暗黑主题的 HTML 看板
    output_html_name = f"report_{symbol}_fundamental.html"
    target_dir = output_dir or fetcher.output_dir
    html_output_path = os.path.abspath(os.path.join(target_dir, output_html_name))
    
    try:
        generator.generate_html_card(report, html_output_path)
    except Exception as e:
        logger.error(f"渲染可视化 HTML 诊断看板失败: {e}")

def main():
    parser = argparse.ArgumentParser(description="个股基本面多维智能体检与巨潮排雷诊断终端")
    parser.add_argument("symbol", type=str, help="股票代码（例如 A股 600519、美股 AAPL）")
    parser.add_argument("--market", type=str, default="AUTO", choices=["CN", "HK", "US", "AUTO"], help="交易市场")
    parser.add_argument("--output-dir", type=str, default=None, help="HTML 看板和截图输出目录")
    parser.add_argument("--no-screenshot", action="store_true", help="启用轻量化提取，不进行 Playwright 雷达图元素截图")
    parser.add_argument("--json-only", action="store_true", help="仅在控制台以格式化 JSON 返回诊断元数据")
    
    args = parser.parse_args()
    
    # 执行异步工作流
    asyncio.run(run_diagnose_workflow(
        symbol=args.symbol,
        market=args.market,
        screenshot=not args.no_screenshot,
        json_only=args.json_only,
        output_dir=args.output_dir
    ))

if __name__ == "__main__":
    main()
