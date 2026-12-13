#!/usr/bin/env python3
"""
SVG Painter - 艺术插画模板生成器

提供三种视觉哲学的模板：Systemic Vision, Warm Minimalist, Geometric Growth
"""

import argparse
from enum import Enum
from html import escape


class VisualPhilosophy(Enum):
    SYSTEMIC = "systemic"      # 系统化视野 - 架构图、技术文档
    WARM = "warm"              # 温暖极简主义 - 治愈系、极简笔记
    GEOMETRIC = "geometric"    # 几何增长 - 投资理财、成长模型


class Colors:
    """预定义颜色调色板"""
    
    SYSTEMIC = {
        "bg": "#0d1117",
        "grid": "#21262d",
        "line": "#58a6ff",
        "highlight": "#f0e68c",
        "text": "#c9d1d9",
    }
    
    WARM = {
        "bg": "#faf8f5",
        "grid": "#e8e4df",
        "line": "#8b7355",
        "highlight": "#c4a484",
        "text": "#5c5550",
    }
    
    GEOMETRIC = {
        "bg": "#1a1a1a",
        "grid": "#2d2d2d",
        "line": "#50c878",
        "highlight": "#ffd700",
        "text": "#e0e0e0",
    }


class SVGTemplate:
    """SVG 模板生成器"""
    
    def __init__(self, width: int = 800, height: int = 300):
        self.width = width
        self.height = height
        self.elements = []
        self.defs = []
    
    def add_def(self, content: str):
        self.defs.append(content)
    
    def add_element(self, content: str):
        self.elements.append(content)
    
    def add_grid(self, color: str, spacing: int = 20):
        lines = []
        for i in range(0, self.width, spacing):
            lines.append(f'<line x1="{i}" y1="0" x2="{i}" y2="{self.height}" stroke="{color}" stroke-width="0.5"/>')
        for i in range(0, self.height, spacing):
            lines.append(f'<line x1="0" y1="{i}" x2="{self.width}" y2="{i}" stroke="{color}" stroke-width="0.5"/>')
        self.add_element("\n".join(lines))
    
    def add_text(self, x: int, y: int, text: str, color: str = "#c9d1d9", size: int = 14):
        self.add_element(
            f'<text x="{x}" y="{y}" fill="{color}" font-family="monospace" font-size="{size}">{escape(text)}</text>'
        )
    
    def add_rect(self, x: int, y: int, w: int, h: int, fill: str = "none", stroke: str = "#58a6ff", stroke_width: int = 1, rx: int = 4):
        self.add_element(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}" rx="{rx}"/>')
    
    def add_circle(self, cx: int, cy: int, r: int, fill: str = "none", stroke: str = "#58a6ff", stroke_width: int = 1):
        self.add_element(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}"/>')
    
    def add_line(self, x1: int, y1: int, x2: int, y2: int, stroke: str = "#58a6ff", stroke_width: int = 1):
        self.add_element(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{stroke_width}"/>')
    
    def add_path(self, d: str, fill: str = "none", stroke: str = "#58a6ff", stroke_width: int = 1):
        self.add_element(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}"/>')
    
    def add_arrow(self, x1: int, y1: int, x2: int, y2: int, color: str = "#58a6ff"):
        self.add_line(x1, y1, x2, y2, color)
        angle = 0.3
        dx = x2 - x1
        dy = y2 - y1
        import math
        length = math.sqrt(dx*dx + dy*dy)
        if length == 0:
            return
        ux, uy = dx/length, dy/length
        ex, ey = ux * -1, uy * -1
        ax1 = x2 + int((ex * 10 * math.cos(angle) - ey * 10 * math.sin(angle)))
        ay1 = y2 + int((ex * 10 * math.sin(angle) + ey * 10 * math.cos(angle)))
        ax2 = x2 + int((ex * 10 * math.cos(-angle) - ey * 10 * math.sin(-angle)))
        ay2 = y2 + int((ex * 10 * math.sin(-angle) + ey * 10 * math.cos(-angle)))
        self.add_element(f'<path d="M{x2},{y2} L{ax1},{ay1} M{x2},{y2} L{ax2},{ay2}" stroke="{color}" stroke-width="2" fill="none"/>')
    
    def add_glow(self, x: int, y: int, r: int, color: str = "#58a6ff"):
        self.add_def(f'''
        <filter id="glow-{x}-{y}" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="3" result="coloredBlur"/>
            <feMerge>
                <feMergeNode in="coloredBlur"/>
                <feMergeNode in="SourceGraphic"/>
            </feMerge>
        </filter>
        ''')
        self.add_circle(x, y, r, fill="none", stroke=color, stroke_width=1)
    
    def add_pulse(self, cx: int, cy: int, r: int, color: str = "#58a6ff"):
        self.add_def(f'''
        <circle id="pulse-{cx}-{cy}" cx="{cx}" cy="{cy}" r="{r}" fill="{color}" opacity="0.3">
            <animate attributeName="r" values="{r};{r+10};{r}" dur="2s" repeatCount="indefinite"/>
            <animate attributeName="opacity" values="0.3;0;0.3" dur="2s" repeatCount="indefinite"/>
        </circle>
        ''')
    
    def render(self) -> str:
        defs = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        return f'''<svg viewBox="0 0 {self.width} {self.height}" xmlns="http://www.w3.org/2000/svg">
{defs}
{chr(10).join(self.elements)}
</svg>'''


def create_systemic_template(title: str = "Architecture", width: int = 800, height: int = 300) -> str:
    """Systemic Vision - 架构图模板"""
    colors = Colors.SYSTEMIC
    t = SVGTemplate(width, height)
    
    t.add_rect(0, 0, width, height, fill="#0d1117")
    t.add_grid(colors["grid"], 30)
    
    t.add_text(20, 30, f"// {title}", colors["highlight"], 16)
    t.add_text(20, height - 20, "Systemic Vision", colors["text"], 10)
    
    t.add_rect(50, 100, 120, 60, fill="#161b22", stroke=colors["line"])
    t.add_text(70, 135, "Client", colors["text"], 12)
    
    t.add_rect(340, 100, 120, 60, fill="#161b22", stroke=colors["line"])
    t.add_text(360, 135, "API", colors["text"], 12)
    
    t.add_rect(630, 100, 120, 60, fill="#161b22", stroke=colors["line"])
    t.add_text(650, 135, "Data", colors["text"], 12)
    
    t.add_arrow(170, 130, 340, 130, colors["line"])
    t.add_arrow(460, 130, 630, 130, colors["line"])
    
    t.add_glow(110, 130, 8, colors["highlight"])
    
    return t.render()


def create_warm_template(title: str = "Minimalist", width: int = 800, height: int = 300) -> str:
    """Warm Minimalist - 温暖极简模板"""
    colors = Colors.WARM
    t = SVGTemplate(width, height)
    
    t.add_rect(0, 0, width, height, fill=colors["bg"])
    
    t.add_text(40, 60, title, colors["line"], 28)
    
    points = [(100, 200), (200, 180), (300, 220), (400, 170), (500, 190), (600, 160), (700, 180)]
    path_d = f"M {points[0][0]} {points[0][1]}"
    for x, y in points[1:]:
        path_d += f" Q {(x-50)} {(y+30)} {x} {y}"
    t.add_path(path_d, fill="none", stroke=colors["highlight"], stroke_width=3)
    
    for x, y in points:
        t.add_circle(x, y, 4, fill=colors["highlight"])
    
    t.add_text(40, height - 20, "Warm Minimalist", colors["text"], 10)
    
    return t.render()


def create_geometric_template(title: str = "Growth", width: int = 800, height: int = 300) -> str:
    """Geometric Growth - 几何增长模板"""
    colors = Colors.GEOMETRIC
    t = SVGTemplate(width, height)
    
    t.add_rect(0, 0, width, height, fill=colors["bg"])
    t.add_grid(colors["grid"], 40)
    
    t.add_text(20, 30, f"~ {title}", colors["highlight"], 14)
    
    import math
    cx, cy = width // 2, int(height * 0.67)
    radius = 80
    
    for i in range(6):
        angle = i * math.pi / 3
        x = cx + int(radius * math.cos(angle))
        y = cy + int(radius * math.sin(angle))
        t.add_circle(x, y, 20, fill="none", stroke=colors["line"], stroke_width=2)
        t.add_text(x-10, y+5, str(i+1), colors["text"], 10)
    
    for i in range(6):
        angle1 = i * math.pi / 3
        angle2 = (i + 1) * math.pi / 3
        x1 = cx + int(radius * math.cos(angle1))
        y1 = cy + int(radius * math.sin(angle1))
        x2 = cx + int(radius * math.cos(angle2))
        y2 = cy + int(radius * math.sin(angle2))
        t.add_line(x1, y1, x2, y2, colors["line"], 1)
    
    t.add_pulse(cx, cy, 10, colors["highlight"])
    
    base_y = height - 50
    for i in range(5):
        y = base_y - i * 15
        width = 30 + i * 40
        x = cx - width // 2
        gradient_id = f"gradient-{i}"
        t.add_def(f'''
        <linearGradient id="{gradient_id}" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="{colors['highlight']}" stop-opacity="0.8"/>
            <stop offset="100%" stop-color="{colors['line']}" stop-opacity="0.2"/>
        </linearGradient>
        ''')
        t.add_rect(x, y, width, 12, fill=f"url(#{gradient_id})", stroke="none")
    
    t.add_text(20, height - 20, "Geometric Growth", colors["text"], 10)
    
    return t.render()


def main():
    parser = argparse.ArgumentParser(description="SVG Painter - 艺术插画模板生成器")
    parser.add_argument("--style", choices=["systemic", "warm", "geometric"], default="systemic", help="视觉风格")
    parser.add_argument("--title", default="Demo", help="标题")
    parser.add_argument("--width", type=int, default=800, help="宽度")
    parser.add_argument("--height", type=int, default=300, help="高度")
    parser.add_argument("--output", "-o", help="输出文件路径")
    
    args = parser.parse_args()
    
    if args.style == "systemic":
        svg = create_systemic_template(args.title, args.width, args.height)
    elif args.style == "warm":
        svg = create_warm_template(args.title, args.width, args.height)
    else:
        svg = create_geometric_template(args.title, args.width, args.height)
    
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"已保存到: {args.output}")
    else:
        print(svg)


if __name__ == "__main__":
    main()
