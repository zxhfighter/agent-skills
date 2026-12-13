#!/usr/bin/env python3
"""
批量 SVG to Image 转换器
"""

import argparse
import sys
from pathlib import Path
from convert import convert_svg


def batch_convert(
    input_dir: str,
    output_dir: str,
    output_format: str = 'png',
    recursive: bool = False,
    **kwargs
)-> dict[str, int]:
    """
    批量转换 SVG 文件
    
    Args:
        input_dir: 输入目录
        output_dir: 输出目录
        output_format: 输出格式
        recursive: 是否递归处理子目录
        **kwargs: 传递给 convert_svg 的其他参数
    """
    input_path = Path(input_dir)
    output_path = Path(output_dir)

    if not input_path.is_dir():
        print(f"❌ 错误: 输入目录不存在: {input_dir}")
        sys.exit(1)

    # 创建输出目录
    output_path.mkdir(parents=True, exist_ok=True)

    # 查找所有 SVG 文件
    if recursive:
        svg_files = sorted(input_path.rglob("*.svg"))
    else:
        svg_files = sorted(input_path.glob("*.svg"))

    if not svg_files:
        print(f"⚠️ 未找到 SVG 文件")
        return {"success": 0, "failed": 0, "total": 0}

    print(f"📁 找到 {len(svg_files)} 个 SVG 文件")
    print()

    # 转换每个文件
    success_count = 0
    fail_count = 0

    for i, svg_file in enumerate(svg_files, 1):
        print(f"[{i}/{len(svg_files)} 处理: {svg_file.name}")

        # 计算相对路径，保持目录结构
        if recursive:
            rel_path = svg_file.relative_to(input_path)
            output_file = output_path / rel_path.with_suffix(f".{output_format}")
            output_file.parent.mkdir(parents=True, exist_ok=True)
        else:
            output_file = output_path / f"{svg_file.stem}.{output_format}"

        try:
            convert_svg(
                input_path=str(svg_file),
                output_path=str(output_file),
                output_format=output_format,
                **kwargs
            )
            success_count += 1
        except Exception as e:
            print(f"   ❌ 失败: {e}")
            fail_count += 1

        print()

    # 统计
    print("=" * 80)
    print(f"✅ 完成: 成功 {success_count}, 失败 {fail_count}")
    print(f"📂 输出目录: {output_dir}")
    print("=" * 80)
    return {"success": success_count, "failed": fail_count, "total": len(svg_files)}


def main():
    parser = argparse.ArgumentParser(
        description="批量 SVG to Image 转换器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 基础批量转换
  python batch_convert.py ./svg_folder/
  
  # 输出为 JPG
  python batch_convert.py ./svg_folder/ --format jpg --quality 85
  
  # 递归处理子目录
  python batch_convert.py ./svg_folder/ --recursive
  
  # 自定义输出目录
  python batch_convert.py ./svg_folder/ --output ./png_folder/
        """
    )

    parser.add_argument("input_dir", help="输入目录")
    parser.add_argument("--output_dir", "-o", default="./output", help="输出目录 (默认: ./output)")
    parser.add_argument("--format", choices=["png", "jpg", "jpeg"], default="png", help="输出格式 (默认: png)")
    parser.add_argument("--recursive", "-r", action="store_true", help="递归处理子目录")
    parser.add_argument("--width", type=int, help="输出宽度")
    parser.add_argument("--height", type=int, help="输出高度")
    parser.add_argument("--scale", type=float, default=3.0, help="缩放比例")
    parser.add_argument("--dpi", type=int, default=300, help="DPI 设置")
    parser.add_argument("--background", help="背景颜色")
    parser.add_argument("--quality", type=int, default=85, help="JPG 质量")
    parser.add_argument("--optimize", action="store_true", help="转换前优化 SVG")

    args = parser.parse_args()

    print("=" * 80)
    print("📦 批量 SVG to Image 转换器")
    print("=" * 80)
    print()
    print(f"📥 输入目录: {args.input_dir}")
    print(f"📤 输出目录: {args.output_dir}")
    print(f"🖼️  输出格式: {args.format.upper()}")
    print(f"🔄 递归处理子目录: {'是' if args.recursive else '否'}")
    print()

    try:
        batch_convert(
            input_dir=args.input_dir,
            output_dir=args.output_dir,
            output_format=args.format,
            recursive=args.recursive,
            width=args.width,
            height=args.height,
            scale=args.scale,
            dpi=args.dpi,
            background=args.background,
            quality=args.quality,
            optimize=args.optimize
        )
    except Exception as e:
            print(f"❌ 错误: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)


if __name__ == "__main__":
    main()
