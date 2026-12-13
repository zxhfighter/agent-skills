#!/usr/bin/env python3
"""
SVG to Image Converter - 将 SVG 转换为 PNG/JPG 图片

增强版：支持缓存、日志、更好的错误处理
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

try:
    import cairosvg
    HAS_CAIROSVG = True
except ImportError:
    HAS_CAIROSVG = False

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

CACHE_DIR = os.path.expanduser("~/.cache/svg-to-image")
CACHE_TTL = timedelta(hours=24)
# CJK 候选字体列表（按优先级排列，覆盖 macOS / Linux / Windows）
CJK_FONT_CANDIDATES = [
    "PingFang SC",           # macOS
    "Heiti SC",              # macOS (STHeiti alias)
    "STHeiti",               # macOS
    "Hiragino Sans GB",      # macOS
    "Noto Sans CJK SC",      # Linux / cross-platform
    "Noto Sans SC",          # Linux / cross-platform
    "Source Han Sans SC",    # cross-platform
    "WenQuanYi Micro Hei",   # Linux
    "Microsoft YaHei",       # Windows
    "SimHei",                # Windows
    "Arial Unicode MS",      # cross-platform
]
GENERIC_FONT_FAMILIES = {
    "serif",
    "sans-serif",
    "monospace",
    "cursive",
    "fantasy",
    "system-ui",
    "emoji",
    "math",
    "fangsong",
}

# ---- 运行时字体可用性检测 ----------------------------------------

_AVAILABLE_CJK_FONTS: list[str] | None = None  # 缓存


def _detect_available_cjk_fonts() -> list[str]:
    """通过 fc-list 检测系统中实际可用的 CJK 字体列表（按 CJK_FONT_CANDIDATES 优先级排序）。"""
    global _AVAILABLE_CJK_FONTS
    if _AVAILABLE_CJK_FONTS is not None:
        return _AVAILABLE_CJK_FONTS

    available: set[str] = set()
    try:
        result = subprocess.run(
            ["fc-list", ":lang=zh", "--format", "%{family}\n"],
            capture_output=True, text=True, timeout=5
        )
        for line in result.stdout.split("\n"):
            for name in line.split(","):
                name = name.strip().strip("'\"").strip()
                if name:
                    available.add(name)
    except Exception as e:
        logger.debug(f"fc-list 检测失败，跳过: {e}")

    # 按优先级过滤
    found = [f for f in CJK_FONT_CANDIDATES if f in available]

    # fallback：如果 fc-list 不可用，使用基础候选列表
    if not found:
        found = list(CJK_FONT_CANDIDATES)
        logger.debug("未能通过 fc-list 确认可用字体，使用默认候选列表")
    else:
        logger.debug(f"检测到可用 CJK 字体: {found}")

    _AVAILABLE_CJK_FONTS = found
    return found


def get_best_cjk_font() -> str | None:
    """返回系统中优先级最高的可用 CJK 字体名，若无则返回 None。"""
    fonts = _detect_available_cjk_fonts()
    return fonts[0] if fonts else None


def is_font_available(font_name: str) -> bool:
    """检查指定字体名是否在系统可用 CJK 字体列表中（大小写不敏感）。"""
    available = _detect_available_cjk_fonts()
    name_lower = font_name.lower()
    return any(f.lower() == name_lower for f in available)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger(__name__)


def ensure_cache_dir():
    os.makedirs(CACHE_DIR, exist_ok=True)


def get_cache_key(content: str, params: dict) -> str:
    """生成缓存键"""
    param_str = json.dumps(params, sort_keys=True)
    return hashlib.sha256((content + param_str).encode()).hexdigest()


def get_cached_result(key: str) -> Optional[str]:
    """获取缓存的结果"""
    cache_file = os.path.join(CACHE_DIR, f"{key}.json")
    if not os.path.exists(cache_file):
        return None
    
    try:
        with open(cache_file, "r") as f:
            data = json.load(f)
        
        cached_at = datetime.fromisoformat(data.get("cached_at", "2000-01-01"))
        if datetime.now() - cached_at > CACHE_TTL:
            return None
        return data.get("output_path")
    except Exception:
        return None


def set_cached_result(key: str, output_path: str):
    """保存缓存结果"""
    ensure_cache_dir()
    cache_file = os.path.join(CACHE_DIR, f"{key}.json")
    try:
        with open(cache_file, "w") as f:
            json.dump({
                "cached_at": datetime.now().isoformat(),
                "output_path": output_path
            }, f)
    except Exception as e:
        logger.warning(f"缓存写入失败: {e}")


def optimize_svg(svg_content: str) -> str:
    """优化 SVG 内容"""
    import re
    svg_content = re.sub(r'\s+', ' ', svg_content)
    svg_content = re.sub(r'>\s+<', '><', svg_content)
    return svg_content.strip()


def contains_cjk_text(content: str) -> bool:
    return bool(re.search(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]", content))


def split_font_families(font_family: str) -> list[str]:
    return [font.strip().strip("\"'") for font in font_family.split(",") if font.strip()]


def format_font_families(fonts: list[str]) -> str:
    # CairoSVG may fail to resolve some family names when they are re-quoted.
    return ", ".join(fonts)


def merge_font_families(font_family: str | None) -> str:
    """将 font-family 中不可用的非通用字体替换为系统实际可用的 CJK 字体。

    CairoSVG/pango 不会对 font-family 列表做跨字体族的 CJK 字形 fallback：
    如果列表中第一个字体不存在，直接显示方块，不会尝试后面的字体。
    因此必须把不可用的首选字体替换掉，而不是追加到后面。
    """
    existing_fonts = split_font_families(font_family or "")
    available_cjk = _detect_available_cjk_fonts()
    available_cjk_lower = {f.lower() for f in available_cjk}
    generic_fonts: list[str] = []
    kept_specific: list[str] = []
    replaced_any = False

    for font in existing_fonts:
        f_lower = font.lower()
        if f_lower in GENERIC_FONT_FAMILIES:
            generic_fonts.append(font)
        elif f_lower in available_cjk_lower:
            # 字体可用，直接保留
            kept_specific.append(font)
        else:
            # 字体不可用：用系统最优先的 CJK 字体替换
            best = get_best_cjk_font()
            if best and best.lower() not in {f.lower() for f in kept_specific}:
                kept_specific.append(best)
                replaced_any = True
                logger.debug(f"字体 '{font}' 不可用，替换为 '{best}'")
            # 不可用的字体名不放入列表，避免 pango 找不到直接显示方块

    if replaced_any or not kept_specific:
        # 确保至少有一个可用的 CJK 字体在列表最前面
        best = get_best_cjk_font()
        if best and (not kept_specific or kept_specific[0].lower() != best.lower()):
            kept_specific = [best] + [f for f in kept_specific if f.lower() != best.lower()]

    # 补充其余可用 CJK 字体作为额外 fallback
    existing_lower = {f.lower() for f in kept_specific}
    for fallback in available_cjk:
        if fallback.lower() not in existing_lower:
            kept_specific.append(fallback)
            existing_lower.add(fallback.lower())

    # 通用字体放最后
    if not generic_fonts:
        generic_fonts = ["sans-serif"]

    return format_font_families(kept_specific + generic_fonts)


def local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def inject_cjk_font_fallbacks(svg_content: str) -> str:
    if not contains_cjk_text(svg_content):
        return svg_content

    try:
        root = ET.fromstring(svg_content)
    except ET.ParseError as exc:
        logger.warning(f"SVG 解析失败，跳过中文字体兜底注入: {exc}")
        return svg_content

    svg_ns = "http://www.w3.org/2000/svg"
    ET.register_namespace("", svg_ns)

    for element in root.iter():
        tag_name = local_name(element.tag)

        if tag_name == "style" and element.text and "font-family" in element.text:
            element.text = re.sub(
                r"font-family\s*:\s*([^;}{]+)",
                lambda match: f"font-family: {merge_font_families(match.group(1).strip())}",
                element.text,
            )

        if tag_name not in {"text", "tspan"}:
            continue

        text_content = "".join(element.itertext()).strip()
        if not contains_cjk_text(text_content):
            continue

        element.set("font-family", merge_font_families(element.get("font-family")))

    return ET.tostring(root, encoding="unicode")


def validate_conversion_args(
    input_path: str,
    output_format: str,
    scale: float,
    dpi: int,
    quality: int,
) -> None:
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"输入文件不存在: {input_path}")
    if output_format not in {"png", "jpg", "jpeg"}:
        raise ValueError(f"不支持的输出格式: {output_format}")
    if scale <= 0:
        raise ValueError("scale 必须大于 0")
    if dpi <= 0:
        raise ValueError("dpi 必须大于 0")
    if not 0 <= quality <= 100:
        raise ValueError("quality 必须在 0-100 之间")


def resolve_output_path(input_path: str, output_path: str | None, output_format: str) -> str:
    if output_path:
        return output_path
    input_name = Path(input_path).stem
    return f"{input_name}.{output_format}"


def reuse_cached_result(cached_path: str, output_path: str) -> str:
    if cached_path == output_path:
        return output_path

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(cached_path, output_path)
    return output_path


def convert_svg(
    input_path: str,
    output_path: str = None,
    output_format: str = 'png',
    width: int = None,
    height: int = None,
    scale: float = 1.0,
    dpi: int = 96,
    background: str = None,
    quality: int = 85,
    optimize: bool = False,
    antialias: int = 2,
    use_cache: bool = True
) -> str:
    """
    将 SVG 转换为图片
    """
    if not HAS_CAIROSVG:
        raise RuntimeError("cairosvg 未安装，请运行: uv add cairosvg")

    validate_conversion_args(input_path, output_format, scale, dpi, quality)
    output_path = resolve_output_path(input_path, output_path, output_format)

    with open(input_path, 'r', encoding='utf-8') as f:
        svg_content = f.read()

    if optimize:
        logger.info("优化 SVG...")
        svg_content = optimize_svg(svg_content)

    svg_content = inject_cjk_font_fallbacks(svg_content)

    params = {
        "format": output_format,
        "width": width,
        "height": height,
        "scale": scale,
        "dpi": dpi,
        "background": background,
        "quality": quality,
        "antialias": antialias,
    }
    
    if use_cache:
        cache_key = get_cache_key(svg_content, params)
        cached = get_cached_result(cache_key)
        if cached and os.path.exists(cached):
            reused_path = reuse_cached_result(cached, output_path)
            logger.info(f"使用缓存: {cached} -> {reused_path}")
            return reused_path

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    kwargs = {'dpi': dpi}
    if scale != 1.0:
        kwargs['scale'] = scale
    if width:
        kwargs['output_width'] = width
    if height:
        kwargs['output_height'] = height
    if background and output_format == 'png':
        kwargs['background_color'] = background

    logger.info(f"转换中... 格式: {output_format.upper()}, DPI: {dpi}, 抗锯齿: {antialias}")

    start_time = time.time()

    try:
        if output_format == 'png':
            cairosvg.svg2png(
                bytestring=svg_content.encode('utf-8'),
                write_to=output_path,
                **kwargs
            )
        elif output_format in ('jpg', 'jpeg'):
            if not background:
                background = '#ffffff'
            
            temp_png = output_path.replace('.jpg', '.png').replace('.jpeg', '.png')
            cairosvg.svg2png(
                bytestring=svg_content.encode('utf-8'),
                write_to=temp_png,
                background_color=background,
                **kwargs
            )
            
            if HAS_PIL:
                img = Image.open(temp_png)
                if img.mode in ('RGBA', 'LA'):
                    bg = Image.new('RGB', img.size, (255, 255, 255))
                    bg.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                    img = bg
                img.save(output_path, 'JPEG', quality=quality)
                os.remove(temp_png)
            else:
                output_path = temp_png
                logger.warning("PIL 未安装，输出为 PNG")
    except Exception as e:
        logger.error(f"转换失败: {e}")
        raise

    elapsed = time.time() - start_time
    file_size = os.path.getsize(output_path)
    
    logger.info(f"✅ 转换完成! 耗时: {elapsed:.2f}s, 大小: {file_size/1024:.1f}KB")

    if use_cache:
        set_cached_result(cache_key, output_path)

    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="SVG to Image Converter",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("input", help="输入 SVG 文件路径")
    parser.add_argument("--output", "-o", help="输出文件路径")
    parser.add_argument("--format", choices=["png", "jpg", "jpeg"], default="png")
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--scale", type=float, default=3.0)
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--background")
    parser.add_argument("--quality", type=int, default=85)
    parser.add_argument("--optimize", action="store_true")
    parser.add_argument("--antialias", type=int, default=2, choices=[0, 1, 2, 3])
    parser.add_argument("--no-cache", action="store_true", help="禁用缓存")

    args = parser.parse_args()

    if not os.path.exists(args.input):
        logger.error(f"输入文件不存在: {args.input}")
        sys.exit(1)

    print("=" * 60)
    print("🎨 SVG to Image Converter")
    print("=" * 60)
    print(f"📥 输入: {args.input}")
    print(f"📤 输出: {args.output or '自动生成'}")
    print(f"🖼️  格式: {args.format.upper()}")
    print()

    try:
        output_path = convert_svg(
            input_path=args.input,
            output_path=args.output,
            output_format=args.format,
            width=args.width,
            height=args.height,
            scale=args.scale,
            dpi=args.dpi,
            background=args.background,
            quality=args.quality,
            optimize=args.optimize,
            antialias=args.antialias,
            use_cache=not args.no_cache
        )

        print()
        print("=" * 60)
        print(f"✅ 成功! 输出: {output_path}")
        print("=" * 60)

    except Exception as e:
        logger.error(f"错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
