#!/usr/bin/env python3
"""
Preflight 依赖与环境校验脚本 - diagnosing-stock-fundamentals
"""

import sys
import logging

# 配置基础日志
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("validate_fundamental")

def check_python_packages():
    """检查所需的 Python 依赖包是否正常安装"""
    packages = {
        "pandas": "pandas>=2.0.0",
        "playwright": "playwright>=1.40.0",
        "yfinance": "yfinance>=0.2.0",
        "curl_cffi": "curl_cffi>=0.6.0",
        "jinja2": "jinja2>=3.0.0",
        "rich": "rich>=13.0.0"
    }
    
    missing = []
    logger.info("开始检查 Python 依赖包...")
    for pkg, spec in packages.items():
        try:
            __import__(pkg)
            logger.info(f"✅ {pkg} 已安装")
        except ImportError:
            missing.append(spec)
            logger.warning(f"❌ {pkg} 未安装")
            
    if missing:
        logger.error("检测到缺失的 Python 依赖包！")
        print("\n[HINT] 请使用以下命令安装缺失依赖：")
        print(f"uv add {' '.join(missing)}")
        return False
        
    logger.info("🎉 所有 Python 依赖包均已安装就绪")
    return True

async def check_playwright_browser():
    """检查 Playwright 浏览器驱动是否已正确安装且能在 headless 模式下正常启动"""
    logger.info("开始检查 Playwright 浏览器驱动环境...")
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.error("无法导入 playwright，请先安装该库。")
        return False
        
    try:
        async with async_playwright() as p:
            logger.info("正在尝试在无头 (Headless) 模式下启动 Chromium...")
            browser = await p.chromium.launch(headless=True)
            await browser.close()
            logger.info("✅ Playwright Chromium 启动测试成功！")
            return True
    except Exception as e:
        logger.error(f"❌ Playwright Chromium 启动失败: {e}")
        print("\n[HINT] 这通常是因为未安装 Chromium 浏览器驱动或系统缺少依赖，请运行：")
        print("uv run playwright install chromium")
        return False

def check_yfinance():
    """检查 yfinance 基础拉取能力"""
    logger.info("开始检查 yfinance 数据源接入状态...")
    try:
        import yfinance as yf
        # 简单实例化，不发出真实网络请求
        yf.Ticker("AAPL")
        logger.info("✅ yfinance 客户端实例化成功")
        return True
    except Exception as e:
        logger.error(f"❌ yfinance 校验失败: {e}")
        return False

async def main():
    print("=" * 60)
    print("  diagnosing-stock-fundamentals - Preflight 环境校验")
    print("=" * 60)
    
    success = True
    
    # 1. 检查 python 包
    if not check_python_packages():
        success = False
        
    # 2. 检查 yfinance
    if success and not check_yfinance():
        success = False
        
    # 3. 检查 playwright 浏览器
    if success and not await check_playwright_browser():
        success = False
        
    print("=" * 60)
    if success:
        print("🎉 [SUCCESS] 前置环境校验 100% 通过！你可以安全地运行基本面诊断技能。")
        sys.exit(0)
    else:
        print("🚨 [FAILED] 环境校验未通过，请根据提示安装缺失的依赖环境后再重试。")
        sys.exit(1)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
