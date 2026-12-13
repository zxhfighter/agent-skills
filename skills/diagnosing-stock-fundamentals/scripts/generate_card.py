#!/usr/bin/env python3
"""
双通道看板生成器 - diagnosing-stock-fundamentals
负责将诊断数据打印为 Rich Terminal 彩色体检卡，并渲染生成 Glassmorphic 科技暗黑主题的 HTML 可视化网页。
"""

import os
import sys
import datetime
import logging
from typing import Dict, Any, Optional
from jinja2 import Environment, FileSystemLoader

logger = logging.getLogger("generate_card")
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# 引入 Rich 库打造极其惊艳的 Terminal 看板
from rich.console import Console, Group
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

console = Console()

class FundamentalCardGenerator:
    """基本面体检卡生成器"""
    
    def __init__(self, template_dir: Optional[str] = None):
        self.template_dir = template_dir or os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "templates")
        )
        
    def generate_terminal_card(self, rep: Dict[str, Any]):
        """在控制台终端渲染极高颜值的 Rich 彩色体检卡"""
        symbol = rep["symbol"]
        name = rep["name"]
        score = rep["score"]
        rating = rep["rating"]
        advice = rep["advice"]
        is_exploded = rep.get("is_exploded", False)
        
        # 1. 建立主面板标题
        title_text = Text()
        if is_exploded:
            title_text.append("🚨 爆雷警告 🚨  ", style="blink bold red")
        title_text.append(f"{name} ({symbol}) 基本面多维健康度诊断", style="bold white")
        
        # 2. 建立基本财务信息子表
        info_table = Table(show_header=True, header_style="bold blue", box=None)
        info_table.add_column("诊断维度", width=25)
        info_table.add_column("评分 (0-5.0)", justify="center", width=14)
        info_table.add_column("体检星级", width=25)
        
        radar = rep["radar_scores"]
        
        def get_stars(val: float) -> str:
            stars = int(val)
            half = "★" if (val - stars) >= 0.5 else ""
            empty = 5 - stars - (1 if half else 0)
            color = "green" if val >= 3.5 else ("yellow" if val >= 2.0 else "red")
            return f"[{color}]" + "★" * stars + half + "☆" * empty + f" ({val})[/]"

        info_table.add_row("盈利能力 (Profitability)", f"{radar['profitability']}", get_stars(radar['profitability']))
        info_table.add_row("偿债安全 (Solvency)", f"{radar['safety']}", get_stars(radar['safety']))
        info_table.add_row("成长质量 (Growth)", f"{radar['growth']}", get_stars(radar['growth']))
        info_table.add_row("估值水位 (Valuation)", f"{radar['valuation']}", get_stars(radar['valuation']))
        info_table.add_row("运营效率 (Efficiency)", f"{radar['efficiency']}", get_stars(radar['efficiency']))
        
        # 3. 建立体检结论与警告列表
        reasons_text = Text()
        reasons_text.append("\n💡 财务体检明细:\n", style="bold blue")
        for r in rep["reasons"][:8]:
            if "🟢" in r:
                reasons_text.append(f"  {r}\n", style="green")
            elif "🔴" in r or "🚨" in r:
                reasons_text.append(f"  {r}\n", style="bold red")
            else:
                reasons_text.append(f"  {r}\n", style="yellow")
                
        # 警告框
        warn_text = Text()
        if rep["warnings"]:
            warn_text.append("\n⚠️ 异常异动预警:\n", style="bold red")
            for w in rep["warnings"][:4]:
                warn_text.append(f"  • {w}\n", style="red")

        # 权威定期报告
        report_text = Text()
        if rep["official_reports"]:
            report_text.append("\n📥 官方信披权威财报 PDF 链接:\n", style="bold blue")
            for idx, r in enumerate(rep["official_reports"][:3]):
                report_text.append(f"  [{idx+1}] {r['title']} ({r['pub_date']})\n", style="cyan")
                report_text.append(f"      地址: {r['pdf_url']}\n", style="dim cyan")

        # 拼接评分面板内容
        score_color = "red" if is_exploded else ("green" if score >= 1.0 else ("yellow" if score >= -1.0 else "red"))
        
        score_panel_text = Text()
        score_panel_text.append(f"【诊断评分】: ", style="bold")
        score_panel_text.append(f"{score} 分 / {rating}\n", style=f"bold {score_color}")
        score_panel_text.append(f"【诊断操作】: {advice}\n", style="bold white")
        
        # 4. 使用 Group 组合所有 Rich 元素
        card_group = Group(
            Panel(score_panel_text, border_style="dim white"),
            info_table,
            reasons_text,
            warn_text,
            report_text
        )
        
        # 5. 打印 Rich Panel
        console.print()
        console.print(Panel(
            card_group,
            title=title_text,
            subtitle="由 OpenClaw 猎风者基本面诊断引擎自动出具",
            border_style="red" if is_exploded else "blue",
            expand=False
        ))
        console.print()

    def generate_html_card(self, rep: Dict[str, Any], output_path: str):
        """将诊断报告渲染为磨砂玻璃暗黑科技风格的 HTML 体检卡网页"""
        env = Environment(loader=FileSystemLoader(self.template_dir))
        try:
            template = env.get_template("fundamental_template.html")
        except Exception as e:
            logger.error(f"加载 HTML 模板失败，请确认路径: {self.template_dir}. 错误: {e}")
            raise e
            
        # 渲染需要的动态字典变量
        render_data = {
            **rep,
            "datetime": datetime,
            # 将绝对图片路径转换为本地或相对浏览器可解析的路径
            "radar_screenshot": self._sanitize_screenshot_path(rep.get("radar_screenshot"))
        }
        
        html_content = template.render(render_data)
        
        # 写入物理磁盘
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(html_content)
            logger.info(f"[HTML Render] 个股基本面诊断可视化看板成功输出至: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"[HTML Render] 输出 HTML 看板异常: {e}")
            raise e

    def _sanitize_screenshot_path(self, path: Optional[str]) -> Optional[str]:
        """对 Playwright 截图文件路径进行标准化，以便本地浏览器或研报正常以 file:// 渲染"""
        if not path:
            return None
        abs_path = os.path.abspath(path)
        # 转为 file:// 格式，或者如果在同一目录可以使用相对路径。
        # 这里使用 file:/// 绝对链接确保在任何本地浏览器都能一击即开
        return f"file://{abs_path}"

# 简单自测
if __name__ == "__main__":
    generator = FundamentalCardGenerator()
    test_rep = {
        "symbol": "600519",
        "name": "贵州茅台",
        "market": "CN",
        "score": 3.2,
        "rating": "🏆 卓越 (Excellent)",
        "advice": "基本面极其优秀，建议长期建仓持有。",
        "radar_scores": {
            "profitability": 4.8,
            "safety": 4.5,
            "growth": 4.0,
            "valuation": 2.0,
            "efficiency": 3.8
        },
        "reasons": [
            "🟢 盈利极佳：最新 ROE 为 30.5%，赚钱效率极强",
            "🟢 偿债稳健：资产负债率仅 12.5%，几无财务违约风险",
            "🔴 估值偏高：PE-TTM 为 28.5 倍，安全水位较低"
        ],
        "warnings": ["负债警戒：总负债比率略微抬头"],
        "is_exploded": False,
        "radar_screenshot": "~/.local/share/agent-skills/invest/report_600519_radar.png",
        "official_reports": [
            {
                "title": "2025年第一季度报告",
                "pub_date": "2025-04-20",
                "pdf_url": "http://static.cninfo.com.cn/example.pdf"
            }
        ]
    }
    
    # 1. 测试控制台打印
    generator.generate_terminal_card(test_rep)
    
    # 2. 测试 HTML 生成
    output_html = os.path.abspath("./report_test.html")
    generator.generate_html_card(test_rep, output_html)
