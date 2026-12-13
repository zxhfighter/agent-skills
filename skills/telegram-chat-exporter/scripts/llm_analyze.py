#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram 群聊投资信号分析工具
- 预过滤无意义消息
- 分段生成投资导向的分析 Prompt
- 默认通过 OpenRouter API (openai SDK) 调用 LLM
- 支持 fallback 到 gemini/opencode CLI
- 支持 --prompt-only 手动模式
"""

import os
import json
import re
import argparse
import subprocess
import tempfile
from typing import List, Optional

import pandas as pd

# 在 cron 里 stdout 常被管道重定向，块缓冲会让看门狗看不到任何进度而误杀任务
try:
    import sys as _sys
    _sys.stdout.reconfigure(line_buffering=True)
    _sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass


# ============================================================
# 消息预过滤
# ============================================================

# 无意义消息模式
NOISE_PATTERNS = [
    r'^[\s]*$',                          # 纯空白
    r'^[😀-🙏🌀-🗿🤐-🤿🥀-🥶🦀-🦹🧀-🧿🩰-🩴🪀-🪕]+$',  # 纯 emoji（常见范围）
    r'^\[Media\]$',                      # 纯媒体无文字
    r'^https?://\S+$',                   # 纯链接无评论
    r'^\d+$',                            # 纯数字
    r'^[\.。，,!！？?~～]+$',             # 纯标点
    r'^(haha|哈哈|嗯|ok|好的|收到|666|👍|🙏|谢谢|thanks)\s*$',  # 常见无信息量回复
]

NOISE_COMPILED = [re.compile(p, re.IGNORECASE | re.UNICODE) for p in NOISE_PATTERNS]


def is_noise_message(text: Optional[str]) -> bool:
    """判断消息是否为无意义噪音"""
    if not text or not isinstance(text, str):
        return True
    text = text.strip()
    if len(text) < 2:
        return True
    for pattern in NOISE_COMPILED:
        if pattern.match(text):
            return True
    return False


def filter_messages(df: pd.DataFrame) -> pd.DataFrame:
    """过滤无意义消息，保留有分析价值的内容"""
    original_count = len(df)
    mask = df['text'].apply(lambda x: not is_noise_message(x))
    filtered = df[mask].copy()
    removed = original_count - len(filtered)
    print(f"[+] 预过滤: 原始 {original_count} 条 → 保留 {len(filtered)} 条（过滤 {removed} 条噪音消息）")
    return filtered


# ============================================================
# 分段处理
# ============================================================

def split_chat_context(df: pd.DataFrame, messages_per_chunk: int = 200) -> List[str]:
    """
    将聊天记录分割成适合大模型上下文的片段
    默认每段最多 200 条消息
    """
    chunks: List[str] = []
    current_chunk = []
    current_length = 0

    # 按时间顺序排序
    if 'date' in df.columns:
        df = df.sort_values('date').reset_index(drop=True)

    for _, row in df.iterrows():
        sender = row['sender_name'] or f"User:{row['sender_id']}"
        text = row['text'] or "[Media]"
        date_str = ""
        if 'date' in row and pd.notna(row['date']):
            date_val = str(row['date'])
            if 'T' in date_val:
                date_str = f"({date_val.split('T')[1][:5]})"
            elif len(date_val) >= 16:
                date_str = f"({date_val[11:16]})"

        # 将消息内的换行替换为单个空格，减少文本行数
        text_content = str(text).replace('\n', ' ')
        line = f"[{sender}]{date_str}:{text_content}\n"
        current_chunk.append(line)
        current_length += 1

        if current_length >= messages_per_chunk:
            chunks.append(''.join(current_chunk))
            current_chunk = []
            current_length = 0

    if current_chunk:
        chunks.append(''.join(current_chunk))

    print(f"[+] 聊天记录分割为 {len(chunks)} 段，每段 <= {messages_per_chunk} 条消息")
    return chunks


# ============================================================
# 投资导向 Prompt 模板
# ============================================================

SEGMENT_ANALYSIS_PROMPT = """你是一位专业的投资分析师。以下是 Telegram 投资群聊的一段聊天记录（第 {chunk_idx}/{total_chunks} 段）。

请从投资角度进行深度分析，提取以下信息：

## 1. 投资标的识别
列出群友讨论的所有投资标的（股票、ETF、加密货币、期货等），给出：
- 标的名称和代码（如：A股用 600xxx/SZxxxxxx 格式，美股用 $AAPL 格式，加密货币用 BTC/ETH 等）
- 热度（高/中/低，根据讨论频次判断）

## 2. 多空情绪分析
对每个标的，总结群友的多空看法：
- 看多的理由和持有该观点的人
- 看空的理由和持有该观点的人
- 争议点

## 3. 买卖点与关键价位
提取群友提到的具体价位信息：
- 建议买入价位/区间
- 目标卖出价位
- 止损位
- 加仓/减仓建议

## 4. 宏观与事件驱动
- 影响市场的宏观事件、政策、数据
- 行业趋势和板块轮动信号

## 5. 信息源与资源
- 分享的研报、文章、数据源链接
- 分析深度较高的发言者（标注用户名）

---

聊天记录如下：

{chunk}

---

请用**中文**给出结构化分析，重点突出可操作的投资信号。如果某一项在本段聊天中没有出现，简要标注"本段未涉及"即可。"""


FINAL_SUMMARY_PROMPT = """你是一位专业的投资分析师。以下是对 Telegram 投资群聊分段分析得到的总结。请基于这些分段总结，输出一份完整的投资信号报告。

{combined_summaries}

---

请输出以下结构的完整报告：

# 📊 Telegram 群聊投资信号报告

## 一、标的汇总表

| 标的 | 代码 | 类型 | 多空倾向 | 讨论热度 | 关键价位 | 主要逻辑 |
|------|------|------|---------|---------|---------|---------| 

（多空倾向用: 🟢强烈看多 / 🟡偏多 / ⚪中性 / 🟠偏空 / 🔴强烈看空）

## 二、投资机会排行（按共识度和信息质量排序）
对每个有价值的投资机会详细展开：
- 看多逻辑
- 风险因素
- 建议操作和关键价位

## 三、风险提示
群中提到的主要风险和看空逻辑汇总。

## 四、宏观环境
影响当前市场的宏观事件和趋势。

## 五、高价值信息源
- 分析深度较高的发言者
- 推荐的研报/资源/工具

## 六、总结观察
整体讨论的信息质量、群氛围、值得关注的信号。

---

请用中文输出，结构清晰，重点突出可操作的投资信号。"""


# ============================================================
# LLM 调用 — OpenRouter API（默认）
# ============================================================

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_DEFAULT_MODEL = "google/gemini-2.5-flash"


def _get_openrouter_config():
    """从环境变量获取 OpenRouter 配置"""
    from dotenv import load_dotenv
    load_dotenv()
    api_key = os.environ.get('OPENROUTER_API_KEY', '')
    model = os.environ.get('OPENROUTER_MODEL', OPENROUTER_DEFAULT_MODEL)
    base_url = os.environ.get('OPENROUTER_BASE_URL', OPENROUTER_BASE_URL)

    # 兜底：OPENROUTER_API_KEY 为空时，回退至标准环境变量 DEEPSEEK_API_KEY（可配置于仓库根 .env）
    if not api_key:
        deepseek_key = os.environ.get('DEEPSEEK_API_KEY', '').strip()
        if deepseek_key:
            api_key = deepseek_key
            base_url = os.environ.get('DEEPSEEK_BASE_URL', 'https://api.deepseek.com/v1')
            model = os.environ.get('DEEPSEEK_MODEL', 'deepseek-chat')
            print('[+] 未设置 OPENROUTER_API_KEY，回退到 DEEPSEEK_API_KEY 凭据')
    return api_key, model, base_url


def call_llm_api(prompt: str, model: Optional[str] = None) -> Optional[str]:
    """
    通过 OpenRouter API (openai SDK) 调用 LLM

    环境变量：
        OPENROUTER_API_KEY  - API 密钥（必须）
        OPENROUTER_MODEL    - 模型（默认: google/gemini-2.5-flash）
        OPENROUTER_BASE_URL - API 地址（默认: https://openrouter.ai/api/v1）

    Args:
        prompt: 要发送给 LLM 的 prompt 文本
        model: 可选的模型覆盖

    Returns:
        LLM 的回复文本，失败返回 None
    """
    try:
        from openai import OpenAI
    except ImportError:
        print("[-] openai 未安装，请运行: uv add openai --optional ai && uv sync --extra ai")
        return None

    api_key, default_model, base_url = _get_openrouter_config()
    if not api_key:
        print("[-] 未设置 OPENROUTER_API_KEY 环境变量")
        return None

    use_model = model or default_model

    # 显式超时：openai SDK 默认 600s 且带重试，一次卡死就足够让 cron 不活动看门狗杀掉整个任务
    _req_timeout = float(os.environ.get('LLM_REQUEST_TIMEOUT', '120'))
    client = OpenAI(
        base_url=base_url,
        api_key=api_key,
        timeout=_req_timeout,
        max_retries=1,
    )

    try:
        response = client.chat.completions.create(
            model=use_model,
            messages=[
                {"role": "user", "content": prompt}
            ],
        )
        content = response.choices[0].message.content
        if content:
            return content.strip()
        print("[-] API 返回空内容")
        return None

    except Exception as e:
        print(f"[-] API 调用失败: {e}")
        return None


# ============================================================
# LLM 调用 — Gemini API CLI（主）与 DeepSeek API（兜底）
# ============================================================

GEMINI_API_CLI_DEFAULT_PATH = os.path.expanduser('~/.local/bin/gemini-api')
GEMINI_API_DEFAULT_MODEL = 'gemini-4-hydrogen'
LLM_ROUTE_EVENTS: List[str] = []


def format_actual_routes() -> str:
    """返回本次进程内成功完成的真实 LLM 路由，避免报告标签误报。"""
    gemini_count = LLM_ROUTE_EVENTS.count('gemini-api')
    deepseek_count = LLM_ROUTE_EVENTS.count('deepseek-fallback')
    parts = []
    if gemini_count:
        parts.append(f'gemini-api ×{gemini_count}')
    if deepseek_count:
        parts.append(f'DeepSeek fallback ×{deepseek_count}')
    return ' + '.join(parts) if parts else '无成功 LLM 调用'


def call_gemini_api_cli(prompt: str, model: Optional[str] = None) -> Optional[str]:
    """通过 Google 官方 gemini-api CLI 调用 Gemini（生产主路径）。"""
    from dotenv import load_dotenv
    load_dotenv()

    cli_path = os.environ.get('GEMINI_API_CLI', GEMINI_API_CLI_DEFAULT_PATH)
    use_model = model or os.environ.get('GEMINI_API_MODEL', GEMINI_API_DEFAULT_MODEL)
    timeout = float(os.environ.get('GEMINI_API_TIMEOUT', '120'))

    if not os.path.isfile(cli_path) or not os.access(cli_path, os.X_OK):
        print(f"[-] Gemini API CLI 不可用: {cli_path}")
        return None
    if not os.environ.get('GEMINI_API_KEY'):
        print('[-] Gemini API CLI 未配置 GEMINI_API_KEY')
        return None

    command = [
        cli_path,
        '--no-interactive',
        '--timeout', f'{timeout:g}s',
        'generate',
        '--stdin',
        '--stream=false',
        '--model', use_model,
    ]
    print(f"[+] 调用 Gemini API CLI（模型: {use_model}）...")
    try:
        result = subprocess.run(
            command,
            input=prompt,
            capture_output=True,
            text=True,
            timeout=timeout + 15,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(f"[-] Gemini API CLI 超时（{timeout:g}秒）")
        return None
    except OSError as exc:
        print(f"[-] Gemini API CLI 无法启动: {exc}")
        return None

    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().replace('\n', ' ')
        print(f"[-] Gemini API CLI 失败（exit {result.returncode}）: {detail[:500]}")
        return None

    output = result.stdout.strip()
    if not output:
        print('[-] Gemini API CLI 返回空内容')
        return None
    return output


def call_llm_cli(prompt: str, tool: str = 'gemini', model: Optional[str] = None) -> Optional[str]:
    """保留历史 CLI 手段，仅用于显式指定 gemini/opencode。"""
    if tool == 'gemini-api':
        return call_gemini_api_cli(prompt, model=model)

    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write(prompt)
        prompt_file = f.name

    try:
        if tool == 'gemini':
            command = ['gemini', '-p', '请仔细分析以上输入内容并完成分析任务']
            if model:
                command[1:1] = ['-m', model]
            result = subprocess.run(command, input=prompt, capture_output=True, text=True, timeout=300, check=False)
        elif tool == 'opencode':
            tool_path = 'opencode'
            for candidate in [os.path.expanduser('~/.opencode/bin/opencode'), '/usr/local/bin/opencode']:
                if os.path.exists(candidate):
                    tool_path = candidate
                    break
            command = [tool_path, 'run', '请仔细分析附件中的内容并完成分析任务', '-f', prompt_file]
            if model:
                command[1:1] = ['-m', model]
            result = subprocess.run(command, capture_output=True, text=True, timeout=300, check=False)
        else:
            print(f"[-] 不支持的 CLI 工具: {tool}")
            return None

        if result.returncode != 0:
            print(f"[-] {tool} 调用失败（exit {result.returncode}）: {(result.stderr or result.stdout)[:500]}")
            return None
        output = result.stdout.strip()
        return output if output else None
    except subprocess.TimeoutExpired:
        print(f"[-] {tool} 调用超时（5分钟）")
        return None
    except FileNotFoundError:
        print(f"[-] 找不到 {tool} 命令")
        return None
    finally:
        try:
            os.unlink(prompt_file)
        except OSError:
            pass


# ============================================================
# 统一 LLM 调用入口
# ============================================================

def call_llm(prompt: str, tool: str = 'auto', model: Optional[str] = None) -> Optional[str]:
    """主路径 Gemini API CLI；失败后才回退项目既有 DeepSeek/OpenAI 兼容 API。"""
    if tool == 'auto':
        result = call_gemini_api_cli(prompt, model=model)
        if result:
            LLM_ROUTE_EVENTS.append('gemini-api')
            return result
        print('[!] Gemini API CLI 不可用或调用失败，回退到 DeepSeek API...')
        # --model 在 auto 模式下只覆盖 Gemini；DeepSeek 使用项目 .env 的独立模型配置。
        result = call_llm_api(prompt, model=os.environ.get('DEEPSEEK_FALLBACK_MODEL') or None)
        if result:
            LLM_ROUTE_EVENTS.append('deepseek-fallback')
        return result
    if tool == 'api':
        return call_llm_api(prompt, model=model)
    return call_llm_cli(prompt, tool=tool, model=model)


# ============================================================
# 主流程
# ============================================================

def generate_analysis_prompt(chunk: str, chunk_idx: int, total_chunks: int) -> str:
    """生成投资分析 prompt"""
    return SEGMENT_ANALYSIS_PROMPT.format(
        chunk_idx=chunk_idx + 1,
        total_chunks=total_chunks,
        chunk=chunk,
    )


def generate_final_summary_prompt(all_summaries: List[str]) -> str:
    """生成最终全局总结 prompt"""
    combined = '\n\n'.join([f"=== 分段 {i+1} 分析 ===\n{s}" for i, s in enumerate(all_summaries)])
    return FINAL_SUMMARY_PROMPT.format(combined_summaries=combined)


def load_data(input_path: str) -> pd.DataFrame:
    """加载聊天数据"""
    ext = os.path.splitext(input_path)[1].lower()
    if ext == '.json':
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return pd.DataFrame(data)
    elif ext == '.csv':
        return pd.read_csv(input_path, encoding='utf-8')
    else:
        raise ValueError(f"不支持的文件格式: {ext}")


def main():
    parser = argparse.ArgumentParser(description='Telegram 群聊投资信号分析')
    parser.add_argument('input', help='输入文件路径 (.json 或 .csv)')
    parser.add_argument('--output', '-o', help='输出分析结果路径 (.md)')
    parser.add_argument('--chunk-size', '-c', type=int, default=2000, help='每段多少条消息 (默认: 2000)')
    parser.add_argument('--prompt-only', '-p', action='store_true',
                        help='只生成 prompt 文件，不自动调用 LLM（手动模式）')
    parser.add_argument('--tool', '-t', choices=['auto', 'gemini-api', 'api', 'gemini', 'opencode'], default='auto',
                        help='LLM 调用方式: auto（Gemini API CLI 主、DeepSeek 兜底，默认）/ gemini-api / api（仅 DeepSeek）/ gemini / opencode')
    parser.add_argument('--model', '-m', help='覆盖 Gemini API CLI 模型（auto 模式不影响 DeepSeek 兜底模型）')
    parser.add_argument('--no-filter', action='store_true', help='跳过消息预过滤')
    args = parser.parse_args()

    # 加载数据
    print(f"[+] 加载数据: {args.input}")
    df = load_data(args.input)
    print(f"[+] 共 {len(df)} 条消息")

    # 预过滤
    if not args.no_filter:
        df = filter_messages(df)
    else:
        print("[+] 跳过消息预过滤")

    if len(df) == 0:
        print("[-] 过滤后没有有效消息，退出")
        return

    # 分段
    chunks = split_chat_context(df, messages_per_chunk=args.chunk_size)

    # 生成 prompts
    all_prompts = []
    for i, chunk in enumerate(chunks):
        prompt = generate_analysis_prompt(chunk, i, len(chunks))
        all_prompts.append(prompt)

    # 确定输出路径
    if args.output is None:
        base = os.path.splitext(args.input)[0]
        output_base = base
    else:
        output_base = os.path.splitext(args.output)[0]

    if args.prompt_only:
        # ========== 手动模式：只生成 prompt 文件 ==========
        prompts_file = f"{output_base}_prompts.md"
        with open(prompts_file, 'w', encoding='utf-8') as f:
            f.write("# Telegram 群聊投资信号分析 - Prompts\n\n")
            f.write(f"数据来源: `{args.input}`\n")
            f.write(f"有效消息数: {len(df)}\n")
            f.write(f"分段数: {len(chunks)}\n\n")

            f.write("---\n\n")
            f.write("## 分段分析 Prompts（逐段复制给大模型）\n\n")
            for i, p in enumerate(all_prompts):
                f.write(f"### 第 {i+1}/{len(all_prompts)} 段\n\n")
                f.write("```\n")
                f.write(p)
                f.write("\n```\n\n")

            f.write("---\n\n")
            f.write("## 最终全局总结 Prompt\n\n")
            f.write("将所有分段分析结果替换到下方 prompt 中：\n\n")
            final_prompt = generate_final_summary_prompt(["[粘贴分段分析结果]"])
            f.write("```\n")
            f.write(final_prompt)
            f.write("\n```\n")

        print(f"\n[+] Prompts 已保存到: {prompts_file}")
        print(f"[+] 使用方法:")
        print(f"    1. 逐段复制 prompt 到大模型（Claude/ChatGPT/Gemini）")
        print(f"    2. 保存每个分段的分析结果")
        print(f"    3. 把所有分段分析结果替换到最终 prompt 中")
        print(f"    4. 让大模型生成完整报告")

    else:
        # ========== 自动模式 ==========
        # 标签必须反映真实链路；auto 表示 Gemini API CLI 主、DeepSeek API 兜底。
        if args.tool == 'auto':
            _gemini_model = args.model or os.environ.get('GEMINI_API_MODEL', GEMINI_API_DEFAULT_MODEL)
            tool_label = f"gemini-api({_gemini_model}) → DeepSeek fallback"
        elif args.tool == 'gemini-api':
            _gemini_model = args.model or os.environ.get('GEMINI_API_MODEL', GEMINI_API_DEFAULT_MODEL)
            tool_label = f"gemini-api({_gemini_model})"
        elif args.tool == 'api':
            _cfg_key, _cfg_model, _cfg_base = _get_openrouter_config()
            _host = _cfg_base.split('//')[-1].split('/')[0] if _cfg_base else 'unknown'
            tool_label = f"{args.model or _cfg_model} @ {_host}"
        else:
            tool_label = args.tool
        print(f"\n[+] 自动分析模式 - 使用 {tool_label}")
        if args.model:
            print(f"[+] Gemini 模型覆盖: {args.model}")
        elif args.tool in {'auto', 'gemini-api'}:
            print(f"[+] Gemini 模型: {os.environ.get('GEMINI_API_MODEL', GEMINI_API_DEFAULT_MODEL)}")
        elif args.tool == 'api':
            _, default_model, _ = _get_openrouter_config()
            print(f"[+] DeepSeek 模型: {default_model}")

        segment_results: List[str] = ["[等待处理]"] * len(all_prompts)

        if args.tool in {'auto', 'gemini-api', 'api'} and len(all_prompts) > 1:
            print(f"\n[+] 启用并发处理 ({len(all_prompts)} 个并发请求)...")
            import concurrent.futures
            
            def process_chunk(idx: int, prompt: str) -> tuple[int, Optional[str]]:
                print(f"[+] 正在请求第 {idx+1}/{len(all_prompts)} 段...")
                return idx, call_llm(prompt, tool=args.tool, model=args.model)

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(10, len(all_prompts))) as executor:
                futures = {executor.submit(process_chunk, i, p): i for i, p in enumerate(all_prompts)}
                for future in concurrent.futures.as_completed(futures):
                    i = futures[future]
                    try:
                        result = future.result()[1]
                        if result:
                            segment_results[i] = result
                            print(f"[+] 第 {i+1} 段分析完成 ({len(result)} 字)")
                            seg_file = f"{output_base}_segment_{i+1}.md"
                            with open(seg_file, 'w', encoding='utf-8') as f:
                                f.write(f"# 分段 {i+1}/{len(all_prompts)} 分析结果\n\n{result}")
                        else:
                            segment_results[i] = f"[第 {i+1} 段分析失败]"
                            print(f"[-] 第 {i+1} 段分析失败")
                    except Exception as e:
                        segment_results[i] = f"[第 {i+1} 段分析异常: {e}]"
                        print(f"[-] 第 {i+1} 段分析异常: {e}")
        else:
            # 串行处理 (CLI fallback or single chunk)
            for i, prompt in enumerate(all_prompts):
                print(f"\n{'='*60}")
                print(f"[+] 分析第 {i+1}/{len(all_prompts)} 段...")
                print(f"{'='*60}")

                result = call_llm(prompt, tool=args.tool, model=args.model)
                if result:
                    segment_results[i] = result
                    print(f"[+] 第 {i+1} 段分析完成 ({len(result)} 字)")

                    seg_file = f"{output_base}_segment_{i+1}.md"
                    with open(seg_file, 'w', encoding='utf-8') as f:
                        f.write(f"# 分段 {i+1}/{len(all_prompts)} 分析结果\n\n")
                        f.write(result)
                    print(f"[+] 分段结果已保存: {seg_file}")
                else:
                    segment_results[i] = f"[第 {i+1} 段分析失败]"
                    print(f"[-] 第 {i+1} 段分析失败，继续下一段")

        # 全局总结
        successful = sum(1 for r in segment_results if not r.startswith('[第'))
        print(f"\n{'='*60}")
        print(f"[+] 分段分析完成: {successful}/{len(all_prompts)} 段成功")
        print(f"[+] 正在生成全局投资信号报告...")
        print(f"{'='*60}")

        final_prompt = generate_final_summary_prompt(segment_results)
        final_result = call_llm(final_prompt, tool=args.tool, model=args.model)
        actual_tool_label = format_actual_routes() if args.tool == 'auto' else tool_label
        print(f"[+] 实际 LLM 路由: {actual_tool_label}")

        # 保存最终报告
        report_file = f"{output_base}_investment_report.md"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(f"<!-- 数据来源: {args.input} -->\n")
            f.write(f"<!-- 分析工具: {actual_tool_label} -->\n")
            f.write(f"<!-- 有效消息: {len(df)} 条 -->\n\n")

            if final_result:
                f.write(final_result)
            else:
                f.write("# ⚠️ 全局总结生成失败\n\n")
                f.write("以下是各分段的独立分析结果：\n\n")
                for i, result in enumerate(segment_results):
                    f.write(f"---\n\n## 分段 {i+1}\n\n{result}\n\n")

        print(f"\n[+] 投资信号报告已保存: {report_file}")

        # 同时保存所有分段结果的汇总
        segments_file = f"{output_base}_segments_all.md"
        with open(segments_file, 'w', encoding='utf-8') as f:
            f.write("# 分段分析结果汇总\n\n")
            for i, result in enumerate(segment_results):
                f.write(f"---\n\n## 分段 {i+1}/{len(all_prompts)}\n\n{result}\n\n")
        print(f"[+] 分段结果汇总已保存: {segments_file}")


if __name__ == '__main__':
    main()
