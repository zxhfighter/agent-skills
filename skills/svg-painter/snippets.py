"""SVG 片段库 - 常用图形快速复用"""

from html import escape


class SVGSnippet:
    """SVG 片段模板"""
    
    @staticmethod
    def arrow(start: tuple, end: tuple, color: str = "#58a6ff", width: int = 2) -> str:
        """箭头线段"""
        x1, y1 = start
        x2, y2 = end
        return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"/><polygon points="{x2},{y2} {x2-8},{y2-4} {x2-8},{y2+4}" fill="{color}"/>'
    
    @staticmethod
    def node(x: int, y: int, label: str, w: int = 100, h: int = 40, color: str = "#161b22", border: str = "#58a6ff") -> str:
        """流程节点"""
        safe_label = escape(label)
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" stroke="{border}" rx="4"/><text x="{x+w//2}" y="{y+h//2+4}" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="12">{safe_label}</text>'
    
    @staticmethod
    def diamond(x: int, y: int, label: str, size: int = 40) -> str:
        """菱形决策节点"""
        safe_label = escape(label)
        return f'<polygon points="{x},{y-size} {x+size},{y} {x},{y+size} {x-size},{y}" fill="#161b22" stroke="#f0e68c" fill-opacity="0.3"/><text x="{x}" y="{y+4}" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="10">{safe_label}</text>'
    
    @staticmethod
    def circle_node(x: int, y: int, label: str, r: int = 20, color: str = "#161b22", border: str = "#58a6ff") -> str:
        """圆形节点"""
        safe_label = escape(label)
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" stroke="{border}"/><text x="{x}" y="{y+4}" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="10">{safe_label}</text>'
    
    @staticmethod
    def database(x: int, y: int, w: int = 60, h: int = 40) -> str:
        """数据库图标"""
        return f'<ellipse cx="{x+w//2}" cy="{y}" rx="{w//2}" ry="10" fill="#161b22" stroke="#58a6ff"/><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#161b22" stroke="#58a6ff"/><ellipse cx="{x+w//2}" cy="{y+h}" rx="{w//2}" ry="10" fill="#161b22" stroke="#58a6ff"/>'
    
    @staticmethod
    def cloud(x: int, y: int, w: int = 80, h: int = 40) -> str:
        """云服务图标"""
        half_w = w // 2
        quarter_w = w // 4
        eighth_w = w // 8
        lower_y = y + int(h * 0.75)
        mid_y = y + int(h * 0.38)
        return (
            f'<path d="M{x+eighth_w},{lower_y} Q{x},{lower_y} {x},{mid_y} '
            f'Q{x},{y} {x+quarter_w},{y} '
            f'Q{x+quarter_w+eighth_w},{y-int(h * 0.25)} {x+half_w+eighth_w},{y} '
            f'Q{x+w-eighth_w},{y} {x+w-eighth_w},{mid_y} '
            f'Q{x+w-eighth_w},{lower_y} {x+half_w+eighth_w},{lower_y}" '
            f'fill="#161b22" stroke="#58a6ff" fill-opacity="0.3"/>'
        )
    
    @staticmethod
    def timeline(start_x: int, y: int, labels: list, spacing: int = 100) -> str:
        """时间线"""
        elements = []
        for i, label in enumerate(labels):
            x = start_x + i * spacing
            safe_label = escape(str(label))
            elements.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#161b22" stroke="#58a6ff"/>')
            elements.append(f'<line x1="{x}" y1="{y}" x2="{x+spacing}" y2="{y}" stroke="#21262d" stroke-width="2"/>')
            elements.append(f'<text x="{x}" y="{y+20}" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="10">{safe_label}</text>')
        return "\n".join(elements)
    
    @staticmethod
    def progress_bar(x: int, y: int, width: int = 200, height: int = 20, progress: float = 0.6, color: str = "#50c878") -> str:
        """进度条"""
        return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="#21262d" rx="4"/><rect x="{x}" y="{y}" width="{int(width*progress)}" height="{height}" fill="{color}" rx="4"/><text x="{x+width//2}" y="{y+14}" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="10">{int(progress*100)}%</text>'
    
    @staticmethod
    def pie_chart(center: tuple, radius: int, data: list[tuple]) -> str:
        """饼图"""
        import math
        cx, cy = center
        elements = []
        start_angle = 0
        for label, value, color in data:
            angle = value * 360
            end_angle = start_angle + angle
            x1 = cx + radius * math.cos(math.radians(start_angle))
            y1 = cy + radius * math.sin(math.radians(start_angle))
            x2 = cx + radius * math.cos(math.radians(end_angle))
            y2 = cy + radius * math.sin(math.radians(end_angle))
            large_arc = 1 if angle > 180 else 0
            elements.append(f'<path d="M{cx},{cy} L{x1},{y1} A{radius},{radius} 0 {large_arc},1 {x2},{y2} Z" fill="{color}" fill-opacity="0.8"/>')
            mid_angle = math.radians(start_angle + angle / 2)
            label_x = cx + (radius * 0.6) * math.cos(mid_angle)
            label_y = cy + (radius * 0.6) * math.sin(mid_angle)
            safe_label = escape(str(label))
            elements.append(
                f'<text x="{label_x:.1f}" y="{label_y:.1f}" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="10">{safe_label}</text>'
            )
            start_angle = end_angle
        return "\n".join(elements)


EXAMPLES = {
    "architecture": '''<svg viewBox="0 0 800 300" xmlns="http://www.w3.org/2000/svg">
<rect width="800" height="300" fill="#0d1117"/>
<text x="20" y="30" fill="#f0e68c" font-family="monospace" font-size="16">// API Gateway Pattern</text>
<rect x="50" y="100" width="100" height="50" fill="#161b22" stroke="#58a6ff" rx="4"/>
<text x="100" y="130" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="12">Client</text>
<rect x="350" y="100" width="100" height="50" fill="#161b22" stroke="#58a6ff" rx="4"/>
<text x="400" y="130" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="12">Gateway</text>
<rect x="650" y="100" width="100" height="50" fill="#161b22" stroke="#58a6ff" rx="4"/>
<text x="700" y="130" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="12">Service</text>
<line x1="150" y1="125" x2="350" y2="125" stroke="#58a6ff" stroke-width="2"/>
<polygon points="340,120 350,125 340,130" fill="#58a6ff"/>
<line x1="450" y1="125" x2="650" y2="125" stroke="#58a6ff" stroke-width="2"/>
<polygon points="640,120 650,125 640,130" fill="#58a6ff"/>
</svg>''',
    
    "timeline": '''<svg viewBox="0 0 600 150" xmlns="http://www.w3.org/2000/svg">
<rect width="600" height="150" fill="#0d1117"/>
<text x="20" y="30" fill="#f0e68c" font-family="monospace" font-size="14">// Product Roadmap</text>
<line x1="50" y1="80" x2="550" y2="80" stroke="#21262d" stroke-width="3"/>
<circle cx="100" cy="80" r="8" fill="#161b22" stroke="#58a6ff"/>
<text x="100" y="110" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="10">Q1</text>
<circle cx="250" cy="80" r="8" fill="#161b22" stroke="#58a6ff"/>
<text x="250" y="110" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="10">Q2</text>
<circle cx="400" cy="80" r="8" fill="#161b22" stroke="#50c878"/>
<text x="400" y="110" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="10">Q3</text>
<circle cx="550" cy="80" r="8" fill="#161b22" stroke="#f0e68c"/>
<text x="550" y="110" fill="#c9d1d9" text-anchor="middle" font-family="monospace" font-size="10">Q4</text>
</svg>''',
    
    "growth": '''<svg viewBox="0 0 400 200" xmlns="http://www.w3.org/2000/svg">
<rect width="400" height="200" fill="#1a1a1a"/>
<text x="20" y="30" fill="#ffd700" font-family="monospace" font-size="14">~ Growth Model</text>
<line x1="50" y1="170" x2="350" y2="170" stroke="#2d2d2d" stroke-width="2"/>
<path d="M 50 170 Q 100 170 150 150 Q 200 130 250 100 Q 300 70 350 40" fill="none" stroke="#50c878" stroke-width="3"/>
<circle cx="50" cy="170" r="4" fill="#50c878"/>
<circle cx="150" cy="150" r="4" fill="#50c878"/>
<circle cx="250" cy="100" r="4" fill="#50c878"/>
<circle cx="350" cy="40" r="6" fill="#ffd700">
    <animate attributeName="r" values="6;8;6" dur="2s" repeatCount="indefinite"/>
</circle>
</svg>''',
}
