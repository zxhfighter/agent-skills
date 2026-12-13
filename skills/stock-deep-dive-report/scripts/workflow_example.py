#!/usr/bin/env python3
"""
数据获取与报告生成完整流程示例

展示如何：
1. 使用 stock-historical-kline 获取 K线数据
2. 使用 stock-deep-dive-report 生成报告
"""

import json
import os
import sys
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

from invest_core.kline_service import fetch_kline_dataframe


def fetch_kline_data(symbol: str, limit: int = 250) -> dict:
    """
    使用 core.kline_service 获取 K线数据

    Args:
        symbol: 股票代码
        limit: 获取数据条数

    Returns:
        包含 kline_data 和 output_path 的字典
    """
    output_file = f"/tmp/kline_{symbol}.json"

    print(f"📥 正在获取 {symbol} K线数据...")

    try:
        result = fetch_kline_dataframe(symbol, market="AUTO", period="day", limit=limit)
        if isinstance(result, dict) and "error" in result:
            print(f"❌ 获取K线失败: {result['error']}")
            return {"error": result["error"]}
        if not isinstance(result, pd.DataFrame) or result.empty:
            print("❌ 获取K线失败: 未获取到有效数据")
            return {"error": "未获取到有效数据"}

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(result.to_json(orient="records", force_ascii=False))

        print(f"✅ K线数据已保存至: {output_file}")
        return {"kline_data_path": output_file}

    except Exception as e:
        print(f"❌ 获取K线异常: {e}")
        return {"error": str(e)}


def generate_report(symbol: str, name: str, analysis_data: dict, kline_path: str):
    """
    使用 stock-deep-dive-report 生成报告

    Args:
        symbol: 股票代码
        name: 股票名称
        analysis_data: 分析数据
        kline_path: K线数据文件路径
    """
    output_file = f"/tmp/report_{symbol}.html"

    config = {
        "symbol": symbol,
        "name": name,
        "kline_json_path": kline_path,
        "output_path": output_file,
        "template_path": os.path.join(SCRIPT_DIR, "../templates/report_template_v2.html"),
        "analysis_data": analysis_data
    }

    config_file = f"/tmp/config_{symbol}.json"
    with open(config_file, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    generate_script = os.path.join(SCRIPT_DIR, "generate_report.py")

    cmd = [sys.executable, generate_script, config_file]

    print(f"📊 正在生成报告...")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode != 0:
            print(f"❌ 生成报告失败: {result.stderr}")
            return False

        print(f"✅ 报告已生成: {output_file}")
        return True

    except Exception as e:
        print(f"❌ 生成报告异常: {e}")
        return False


def main():
    if len(sys.argv) < 3:
        print("用法: python workflow_example.py <股票代码> <股票名称>")
        print("示例: python workflow_example.py 600519 贵州茅台")
        sys.exit(1)

    symbol = sys.argv[1]
    name = sys.argv[2]

    kline_result = fetch_kline_data(symbol)
    if "error" in kline_result:
        print("❌ 流程终止：K线获取失败")
        sys.exit(1)

    analysis_data = {
        "business_model": "高端白酒酿造与销售",
        "competitive_advantage": "品牌壁垒、定价权、渠道优势",
        "pe_ttm": "28.5",
        "pb_ratio": "8.2",
        "roe_5y": "32.5%",
        "financial_analysis": "公司营收持续增长，毛利率稳定在90%以上...",
        "technical_analysis": "K线呈现上升趋势，MACD金叉...",
        "trend_analysis": "成交量配合股价上涨，趋势健康...",
        "news_items": "<div class='news-item'><p>2024年Q3营收同比增长15%</p></div>",
        "risks": "<li>消费降级风险</li><li>政策风险</li>",
        "recommendation": "买入",
        "target_price": "2200",
        "stop_loss": "1600",
        "summary_logic": "长期看好，短期注意回调风险"
    }

    success = generate_report(symbol, name, analysis_data, kline_result["kline_data_path"])

    if success:
        print(f"\n🎉 完整流程执行成功!")
        print(f"   - K线数据: {kline_result['kline_data_path']}")
        print(f"   - 报告文件: /tmp/report_{symbol}.html")
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
