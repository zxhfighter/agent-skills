#!/usr/bin/env python3
"""
公共依赖检查模块

提供 tvscreener 依赖检查和版本验证功能。
"""

import sys
from typing import Optional, Tuple

VERSION_REQUIRED = (3, 10)


def check_python_version() -> bool:
    """检查 Python 版本"""
    if sys.version_info < VERSION_REQUIRED:
        print(f"❌ Python {VERSION_REQUIRED[0]}.{VERSION_REQUIRED[1]}+ required, got {sys.version_info.major}.{sys.version_info.minor}", file=sys.stderr)
        return False
    return True


def check_tvscreener() -> Tuple[bool, Optional[str]]:
    """
    检查 tvscreener 是否已安装

    Returns:
        (是否可用, 错误信息)
    """
    try:
        import tvscreener
        return True, None
    except ImportError as e:
        return False, f"tvscreener not installed: {e}"
    except Exception as e:
        return False, f"tvscreener import error: {e}"


def require_tvscreener() -> "import tvscreener":
    """
    检查 tvscreener，未安装则退出

    Returns:
        tvscreener 模块

    Usage:
        tvs = require_tvscreener()
    """
    if not check_python_version():
        print("❌ Python 版本不足", file=sys.stderr)
        sys.exit(2)

    available, error = check_tvscreener()
    if not available:
        print("❌ 依赖检查失败:", error, file=sys.stderr)
        print("", file=sys.stderr)
        print("请运行以下命令安装:", file=sys.stderr)
        print("  uv add tvscreener", file=sys.stderr)
        sys.exit(2)

    import tvscreener

    return tvscreener


def get_version() -> Optional[str]:
    """获取 tvscreener 版本"""
    try:
        import tvscreener
        return getattr(tvscreener, '__version__', None)
    except Exception:
        return None


if __name__ == "__main__":
    print(f"Python: {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")

    ok, error = check_tvscreener()
    if ok:
        version = get_version()
        print(f"tvscreener: ✅ installed (version: {version or 'unknown'})")
    else:
        print(f"tvscreener: ❌ {error}")
        print("Run: uv add tvscreener")
