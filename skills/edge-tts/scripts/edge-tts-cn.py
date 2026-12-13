#!/usr/bin/env python3
"""
Edge-TTS 中文语音合成脚本
使用 Microsoft Edge 的在线 TTS 服务，无需 API 密钥
"""

import argparse
import asyncio
import sys

def require_edge_tts():
    """确保 edge_tts 已通过项目环境安装。"""
    try:
        import edge_tts as module
    except ImportError as exc:
        print(
            "❌ 未安装 edge-tts，请先运行 `uv sync --extra tts`，"
            "或使用 `uv run python ...` 执行脚本。",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
    return module


edge_tts = None


def get_edge_tts():
    """延迟加载 edge_tts，避免纯文本逻辑在导入阶段就依赖运行时。"""
    global edge_tts
    if edge_tts is None:
        edge_tts = require_edge_tts()
    return edge_tts

# 默认语音
DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"

# 可用中文语音列表
CHINESE_VOICES = {
    "xiaoxiao": "zh-CN-XiaoxiaoNeural",      # 女声 - 中国大陆
    "xiaoyi": "zh-CN-XiaoyiNeural",          # 女声 - 中国大陆
    "yunjian": "zh-CN-YunjianNeural",        # 男声 - 中国大陆
    "yunxi": "zh-CN-YunxiNeural",            # 男声 - 中国大陆
    "yunxia": "zh-CN-YunxiaNeural",          # 男声 - 中国大陆
    "yunyang": "zh-CN-YunyangNeural",        # 男声 - 中国大陆
    "hiumaan": "zh-HK-HiuMaanNeural",        # 女声 - 中国香港
    "hiugaai": "zh-HK-HiuGaaiNeural",        # 女声 - 中国香港
    "wanlung": "zh-HK-WanLungNeural",        # 男声 - 中国香港
    "hsiaochen": "zh-TW-HsiaoChenNeural",    # 女声 - 中国台湾
    "hsiaoyu": "zh-TW-HsiaoYuNeural",        # 女声 - 中国台湾
    "yunjhe": "zh-TW-YunJheNeural",          # 男声 - 中国台湾
}


async def text_to_speech(
    text: str,
    output_file: str,
    voice: str = DEFAULT_VOICE,
    rate: str = "+0%",
    volume: str = "+0%",
    pitch: str = "+0Hz"
) -> None:
    """
    将文本转换为语音
    
    参数:
        text: 要转换的文本
        output_file: 输出音频文件路径
        voice: 语音名称
        rate: 语速调整 (如 "+50%", "-20%")
        volume: 音量调整 (如 "+10%", "-5%")
        pitch: 音调调整 (如 "+10Hz", "-5Hz")
    """
    # 构建语音参数
    voice_params = get_edge_tts().Communicate(
        text=text,
        voice=voice,
        rate=rate,
        volume=volume,
        pitch=pitch
    )
    
    # 保存音频
    await voice_params.save(output_file)
    print(f"✅ 音频已保存: {output_file}")


def list_voices():
    """列出所有可用的中文语音"""
    print("\n🎙️ 可用中文语音列表:")
    print("-" * 60)
    
    categories = {
        "中国大陆女声": ["xiaoxiao", "xiaoyi"],
        "中国大陆男声": ["yunjian", "yunxi", "yunxia", "yunyang"],
        "中国香港女声": ["hiumaan", "hiugaai"],
        "中国香港男声": ["wanlung"],
        "中国台湾女声": ["hsiaochen", "hsiaoyu"],
        "中国台湾男声": ["yunjhe"],
    }
    
    for category, voices in categories.items():
        print(f"\n【{category}】")
        for key in voices:
            if key in CHINESE_VOICES:
                print(f"  --voice {key:12} -> {CHINESE_VOICES[key]}")
    
    print("\n💡 提示: 使用 --voice xiaoxiao 选择语音")
    print("-" * 60)


async def main():
    parser = argparse.ArgumentParser(
        description="Edge-TTS 中文语音合成工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 基础使用（默认女声）
  python edge-tts-cn.py "你好世界"
  
  # 指定输出文件
  python edge-tts-cn.py "你好世界" --output hello.mp3
  
  # 选择男声
  python edge-tts-cn.py "你好世界" --voice yunjian
  
  # 调整语速（加快50%）
  python edge-tts-cn.py "你好世界" --rate +50%
  
  # 调整音量
  python edge-tts-cn.py "你好世界" --volume +10%
  
  # 列出所有可用语音
  python edge-tts-cn.py --list-voices
        """
    )
    
    parser.add_argument("text", nargs="?", help="要转换为语音的文本")
    parser.add_argument("--output", "-o", default="output.mp3", help="输出音频文件名 (默认: output.mp3)")
    parser.add_argument("--voice", "-v", default="xiaoxiao", help="语音名称 (默认: xiaoxiao)")
    parser.add_argument("--rate", "-r", default="+0%", help="语速调整，如 +50%% 或 -20%%")
    parser.add_argument("--volume", "-V", default="+0%", help="音量调整，如 +10%% 或 -5%%")
    parser.add_argument("--pitch", "-p", default="+0Hz", help="音调调整，如 +10Hz 或 -5Hz")
    parser.add_argument("--list-voices", "-l", action="store_true", help="列出所有可用的中文语音")
    
    args = parser.parse_args()
    
    # 列出语音
    if args.list_voices:
        list_voices()
        return
    
    # 检查文本参数
    if not args.text:
        parser.print_help()
        print("\n❌ 错误: 请提供要转换的文本")
        return
    
    # 获取完整语音名称
    voice_key = args.voice.lower()
    if voice_key in CHINESE_VOICES:
        voice = CHINESE_VOICES[voice_key]
        print(f"🎙️ 使用语音: {voice}")
    else:
        voice = args.voice
        print(f"🎙️ 使用语音: {voice}")
    
    print(f"📝 文本: {args.text[:50]}{'...' if len(args.text) > 50 else ''}")
    print(f"💾 输出: {args.output}")
    print("⏳ 正在生成音频...")
    
    # 生成语音
    try:
        await text_to_speech(
            text=args.text,
            output_file=args.output,
            voice=voice,
            rate=args.rate,
            volume=args.volume,
            pitch=args.pitch
        )
        print("✅ 完成!")
    except Exception as e:
        print(f"❌ 错误: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
