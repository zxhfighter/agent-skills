#!/usr/bin/env python3
"""
Markdown 文章转播客脚本
从 Markdown 文件中提取文本，清理格式，然后使用 Edge-TTS 转换为音频
"""

import argparse
import asyncio
import sys
import os
import re

DEFAULT_MAX_CHARS_PER_CHUNK = 1800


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
    """延迟加载 edge_tts，避免纯文本测试在导入阶段强依赖运行时。"""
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
}


EMPHASIS_PATTERNS = [
    re.compile(r"(?<!\w)\*\*(?=\S)(.+?)(?<=\S)\*\*(?!\w)", re.DOTALL),
    re.compile(r"(?<!\w)\*(?=\S)(.+?)(?<=\S)\*(?!\w)", re.DOTALL),
]


def strip_markdown_emphasis(text: str) -> str:
    """移除 Markdown 强调语法，同时避免破坏 snake_case 标识符。"""
    for pattern in EMPHASIS_PATTERNS:
        text = pattern.sub(r"\1", text)
    return text


def split_sentences(text: str):
    """按句末标点粗略切分文本，保留标点。"""
    sentences = re.findall(r".+?(?:[。！？!?；;]+|$)", text, flags=re.DOTALL)
    return [sentence.strip() for sentence in sentences if sentence.strip()]


def split_clauses(text: str):
    """当句子过长时，进一步按短停顿切分。"""
    clauses = re.findall(r".+?(?:[，,：:、]+|$)", text, flags=re.DOTALL)
    return [clause.strip() for clause in clauses if clause.strip()]


def pack_units(units, max_chars, separator):
    """将多个文本单元尽量装配为不超过阈值的块。"""
    chunks = []
    current_chunk = ""

    for unit in units:
        candidate = unit if not current_chunk else f"{current_chunk}{separator}{unit}"
        if len(candidate) <= max_chars:
            current_chunk = candidate
            continue

        if current_chunk:
            chunks.append(current_chunk)
        current_chunk = unit

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def split_oversized_text(text: str, max_chars: int):
    """对超长段落做多级切分，尽量保留自然停顿。"""
    sentence_chunks = []

    for sentence in split_sentences(text):
        if len(sentence) <= max_chars:
            sentence_chunks.append(sentence)
            continue

        for clause in split_clauses(sentence):
            if len(clause) <= max_chars:
                sentence_chunks.append(clause)
                continue

            for start in range(0, len(clause), max_chars):
                sentence_chunks.append(clause[start : start + max_chars].strip())

    return pack_units(sentence_chunks, max_chars, "")


def split_text_for_tts(text: str, max_chars: int = DEFAULT_MAX_CHARS_PER_CHUNK):
    """为长文生成更稳定的上层分段。"""
    if max_chars <= 0:
        raise ValueError("max_chars must be greater than 0")

    paragraphs = [paragraph.strip() for paragraph in re.split(r"\n\s*\n+", text) if paragraph.strip()]
    if not paragraphs:
        return []

    chunks = []
    current_chunk = ""

    for paragraph in paragraphs:
        paragraph_chunks = [paragraph]
        if len(paragraph) > max_chars:
            paragraph_chunks = split_oversized_text(paragraph, max_chars)

        for paragraph_chunk in paragraph_chunks:
            candidate = (
                paragraph_chunk
                if not current_chunk
                else f"{current_chunk}\n\n{paragraph_chunk}"
            )
            if len(candidate) <= max_chars:
                current_chunk = candidate
                continue

            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = paragraph_chunk

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def clean_markdown(text: str) -> str:
    """
    清理 Markdown 格式，提取纯文本
    
    参数:
        text: Markdown 格式文本
    
    返回:
        清理后的纯文本
    """
    # 移除 YAML front matter
    text = re.sub(r'^---[\s\S]*?---\s*', '', text)
    
    # 移除代码块
    text = re.sub(r"```[\s\S]*?```", "", text)

    # 移除图片链接
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
    
    # 移除普通链接，保留链接文本
    text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)
    
    # 移除标题标记（#）
    text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)
    
    # 暂存行内代码，避免后续强调语法处理破坏技术标识符
    inline_code_placeholders = []

    def replace_inline_code(match):
        inline_code_placeholders.append(match.group(1))
        return f"INLINECODETOKEN{len(inline_code_placeholders) - 1}INLINECODETOKEN"

    text = re.sub(r'`([^`]+)`', replace_inline_code, text)

    # 移除加粗和斜体标记
    text = strip_markdown_emphasis(text)
    
    # 移除引用标记
    text = re.sub(r'^>\s*', '', text, flags=re.MULTILINE)
    
    # 移除列表标记
    text = re.sub(r'^[\s]*[-*+]\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'^[\s]*\d+\.\s*', '', text, flags=re.MULTILINE)
    
    # 移除多余的空行（连续多个空行只保留一个）
    text = re.sub(r'\n\s*\n\s*\n', '\n\n', text)
    
    # 移除行尾空格
    text = re.sub(r'[ \t]+$', '', text, flags=re.MULTILINE)
    
    # 恢复行内代码内容
    for index, code_text in enumerate(inline_code_placeholders):
        token = f"INLINECODETOKEN{index}INLINECODETOKEN"
        text = text.replace(token, code_text)
    
    # 移除开头和结尾的空白
    text = text.strip()
    
    return text


async def synthesize_text_chunks(
    text: str,
    output_file: str,
    voice: str,
    rate: str = "+0%",
    volume: str = "+0%",
    pitch: str = "+0Hz",
    max_chars_per_chunk: int = DEFAULT_MAX_CHARS_PER_CHUNK,
) -> int:
    """按上层分段顺序合成音频，降低长文本失败概率。"""
    text_chunks = split_text_for_tts(text, max_chars=max_chars_per_chunk)
    if not text_chunks:
        raise ValueError("没有可供语音合成的文本分段")

    try:
        with open(output_file, "wb") as audio_file:
            for index, chunk_text in enumerate(text_chunks, start=1):
                print(f"🔊 合成分段 {index}/{len(text_chunks)}（{len(chunk_text)} 字符）...")
                communicate = get_edge_tts().Communicate(
                    text=chunk_text,
                    voice=voice,
                    rate=rate,
                    volume=volume,
                    pitch=pitch,
                )
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        audio_file.write(chunk["data"])
    except Exception:
        if os.path.exists(output_file):
            os.remove(output_file)
        raise

    return len(text_chunks)


async def markdown_to_podcast(
    input_file: str,
    output_file: str = None,
    voice: str = DEFAULT_VOICE,
    rate: str = "+0%",
    volume: str = "+0%",
    pitch: str = "+0Hz",
    max_chars_per_chunk: int = DEFAULT_MAX_CHARS_PER_CHUNK,
) -> None:
    """
    将 Markdown 文件转换为播客音频
    
    参数:
        input_file: 输入 Markdown 文件路径
        output_file: 输出音频文件路径（可选，默认根据输入文件名生成）
        voice: 语音名称
        rate: 语速调整
        volume: 音量调整
        pitch: 音调调整
    """
    # 读取 Markdown 文件
    print(f"📖 读取文件: {input_file}")
    with open(input_file, 'r', encoding='utf-8') as f:
        markdown_text = f.read()
    
    # 清理文本
    print("🧹 清理 Markdown 格式...")
    clean_text = clean_markdown(markdown_text)

    if not clean_text:
        raise ValueError("Markdown 清理后没有可用于语音合成的文本内容")
    
    # 生成输出文件名
    if not output_file:
        base_name = os.path.splitext(os.path.basename(input_file))[0]
        output_file = f"{base_name}.mp3"
    
    print(f"📝 文本长度: {len(clean_text)} 字符")
    print(f"🎙️ 使用语音: {voice}")
    print(f"💾 输出文件: {output_file}")
    print(f"✂️ 最大分段长度: {max_chars_per_chunk} 字符")
    print("⏳ 正在生成音频（这可能需要几分钟，请耐心等待...）")
    
    # 生成语音
    try:
        chunk_count = await synthesize_text_chunks(
            text=clean_text,
            output_file=output_file,
            voice=voice,
            rate=rate,
            volume=volume,
            pitch=pitch,
            max_chars_per_chunk=max_chars_per_chunk,
        )
        
        # 获取文件大小
        file_size = os.path.getsize(output_file)
        size_mb = file_size / (1024 * 1024)
        
        print(f"✅ 音频生成完成!")
        print(f"🧩 分段数量: {chunk_count}")
        print(f"📦 文件大小: {size_mb:.1f} MB")
        print(f"💾 保存位置: {os.path.abspath(output_file)}")
        
    except Exception as e:
        print(f"❌ 错误: {e}")
        raise


def list_voices():
    """列出所有可用的中文语音"""
    print("\n🎙️ 可用中文语音列表:")
    print("-" * 60)
    
    categories = {
        "中国大陆女声": ["xiaoxiao", "xiaoyi"],
        "中国大陆男声": ["yunjian", "yunxi", "yunxia", "yunyang"],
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
        description="Markdown 文章转播客工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 基础使用（默认女声）
  python markdown_to_podcast.py article.md
  
  # 指定输出文件
  python markdown_to_podcast.py article.md --output podcast.mp3
  
  # 选择男声
  python markdown_to_podcast.py article.md --voice yunjian
  
  # 调整语速（放慢20%，更清晰）
  python markdown_to_podcast.py article.md --rate -20%
  
  # 调整音量
  python markdown_to_podcast.py article.md --volume +10%
  
  # 列出所有可用语音
  python markdown_to_podcast.py --list-voices
        """
    )
    
    parser.add_argument("input_file", nargs="?", help="输入 Markdown 文件路径")
    parser.add_argument("--output", "-o", help="输出音频文件名（可选）")
    parser.add_argument("--voice", "-v", default="xiaoxiao", help="语音名称 (默认: xiaoxiao)")
    parser.add_argument("--rate", "-r", default="+0%", help="语速调整，如 +50%% 或 -20%% (推荐: -10%% 或 -20%% 更清晰)")
    parser.add_argument("--volume", "-V", default="+0%", help="音量调整，如 +10%% 或 -5%%")
    parser.add_argument("--pitch", "-p", default="+0Hz", help="音调调整，如 +10Hz 或 -5Hz")
    parser.add_argument(
        "--max-chars-per-chunk",
        type=int,
        default=DEFAULT_MAX_CHARS_PER_CHUNK,
        help="长文分段的最大字符数 (默认: 1800)",
    )
    parser.add_argument("--list-voices", "-l", action="store_true", help="列出所有可用的中文语音")
    
    args = parser.parse_args()
    
    # 列出语音
    if args.list_voices:
        list_voices()
        return
    
    # 检查输入文件
    if not args.input_file:
        parser.print_help()
        print("\n❌ 错误: 请提供输入 Markdown 文件路径")
        return
    
    # 检查文件是否存在
    if not os.path.exists(args.input_file):
        print(f"❌ 错误: 文件不存在: {args.input_file}")
        return
    
    # 获取完整语音名称
    voice_key = args.voice.lower()
    if voice_key in CHINESE_VOICES:
        voice = CHINESE_VOICES[voice_key]
    else:
        voice = args.voice
    
    # 生成播客
    await markdown_to_podcast(
        input_file=args.input_file,
        output_file=args.output,
        voice=voice,
        rate=args.rate,
        volume=args.volume,
        pitch=args.pitch,
        max_chars_per_chunk=args.max_chars_per_chunk,
    )


if __name__ == "__main__":
    asyncio.run(main())
