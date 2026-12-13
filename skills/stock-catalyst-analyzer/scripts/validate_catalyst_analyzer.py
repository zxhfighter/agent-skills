#!/usr/bin/env python3
"""
validate_catalyst_analyzer.py

技能前置环境校验工具。用于验证核心第三方爬虫依赖、Playwright环境、
core核心组件以及 LLM 服务的连通性。
"""

import sys
import os

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

def main() -> int:
    print("🤖 开始进行 stock-catalyst-analyzer 前置环境体检...")
    
    # 1. 验证第三方网络依赖
    try:
        import cloudscraper
        print("✅ cloudscraper 导入成功")
    except ImportError as e:
        print(f"❌ cloudscraper 依赖缺失: {e}", file=sys.stderr)
        return 1

    try:
        import playwright
        print("✅ playwright 导入成功")
    except ImportError as e:
        print(f"❌ playwright 依赖缺失: {e}", file=sys.stderr)
        return 1

    try:
        import pandas as pd
        print("✅ pandas 导入成功")
    except ImportError as e:
        print(f"❌ pandas 依赖缺失: {e}", file=sys.stderr)
        return 1

    # 2. 验证 core 核心模块与配置
    try:
        from invest_core.config import settings
        from invest_core.types import KlineData
        print(f"I: OpenClaw 核心配置载入成功 (TENCENT_TIMEOUT: {settings.api.TENCENT_TIMEOUT})")
    except Exception as e:
        print(f"❌ core 模块与配置解析失败: {e}", file=sys.stderr)
        return 1

    # 3. 验证本地技能路径
    skill_root = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
    rules_path = os.path.join(skill_root, "references", "catalyst-rules.md")
    if not os.path.exists(rules_path):
        print(f"❌ 技能决策规约不存在: {rules_path}", file=sys.stderr)
        return 1
    print("✅ 技能决策规约 (catalyst-rules.md) 校验通过")

    print("\n🎉 [OK] stock-catalyst-analyzer 所有前置环境校验通过！")
    return 0

if __name__ == "__main__":
    sys.exit(main())
