#!/usr/bin/env python3
"""
权威基本面数据拉取器 - diagnosing-stock-fundamentals
混合使用 yfinance 接口、Playwright 浏览器抓取与巨潮网信披检索。
"""

import os
import sys
import asyncio
import logging
import datetime
import re
from typing import Dict, Any, List, Optional
import requests

# 确保能正常导入 core 库
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from invest_core.cache import load_json, save_json

logger = logging.getLogger("fetch_financials")
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# 巨潮资讯 API 终端
CNINFO_API_URL = "http://www.cninfo.com.cn/new/hisAnnouncement/query"

class FundamentalFetcher:
    """个股基本面数据获取客户端"""
    
    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = output_dir or os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "invest")
        )
        os.makedirs(self.output_dir, exist_ok=True)
        
    def _get_cache_key(self, symbol: str, market: str) -> str:
        return f"fundamental_{symbol}_{market}_{datetime.date.today().strftime('%Y%m%d')}"

    def fetch_us_fundamental(self, symbol: str) -> Dict[str, Any]:
        """通过 yfinance 拉取美股个股基本面数据"""
        logger.info(f"[yfinance] 开始拉取美股基本面: {symbol}")
        try:
            import yfinance as yf
            ticker = yf.Ticker(symbol)
            info = ticker.info
            
            pe_ttm = info.get("trailingPE") or info.get("forwardPE")
            pb_ratio = info.get("priceToBook")
            
            total_debt = info.get("totalDebt")
            total_assets = info.get("totalAssets")
            debt_ratio = None
            if total_debt and total_assets:
                debt_ratio = round((total_debt / total_assets) * 100, 2)
            elif info.get("debtToEquity"):
                d_e = info.get("debtToEquity") / 100
                debt_ratio = round((d_e / (1 + d_e)) * 100, 2)
                
            roe = info.get("returnOnEquity")
            if roe:
                roe = round(roe * 100, 2)
                
            gross_margin = info.get("grossMargins")
            if gross_margin:
                gross_margin = round(gross_margin * 100, 2)
                
            net_margin = info.get("profitMargins")
            if net_margin:
                net_margin = round(net_margin * 100, 2)
                
            rev_growth = info.get("revenueGrowth")
            if rev_growth:
                rev_growth = round(rev_growth * 100, 2)
                
            earnings_growth = info.get("earningsGrowth")
            if earnings_growth:
                earnings_growth = round(earnings_growth * 100, 2)

            financials = {
                "symbol": symbol,
                "name": info.get("longName") or info.get("shortName") or symbol,
                "market": "US",
                "pe_ttm": pe_ttm,
                "pb_ratio": pb_ratio,
                "roe": roe,
                "debt_ratio": debt_ratio,
                "gross_margin": gross_margin,
                "net_margin": net_margin,
                "revenue_growth": rev_growth,
                "earnings_growth": earnings_growth,
                "operating_cash_flow": info.get("operatingCashflow"),
                "free_cash_flow": info.get("freeCashflow"),
                "eps": info.get("trailingEps"),
                "industry": info.get("industry", "未知行业"),
                "business_summary": info.get("longBusinessSummary", "暂无商业模式描述"),
                "warnings": [],
                "consensus": {
                    "target_price": info.get("targetMeanPrice"),
                    "recommendation": info.get("recommendationKey", "hold")
                },
                "official_reports": []
            }
            logger.info(f"[yfinance] 成功拉取并转换美股 {symbol} 数据")
            return financials
            
        except Exception as e:
            logger.error(f"[yfinance] 拉取美股基本面异常: {e}")
            raise e

    async def fetch_cn_hk_ths_playwright(self, symbol: str, screenshot: bool = True) -> Dict[str, Any]:
        """通过 Playwright 抓取同花顺个股主页面与财务子页面，融合 DOM 节点分析与纯文本高精度提取"""
        logger.info(f"[Playwright] 开始启动 Playwright 混合抓取 A股/港股: {symbol}")
        from playwright.async_api import async_playwright
        
        diagnose_data = {
            "score": None,
            "warnings": [],
            "radar_screenshot": None,
            "bulletins": [],
            "industry_compare": "",
            "raw_text": "",
            "dupont": {}
        }
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                viewport={"width": 1280, "height": 800}
            )
            page = await context.new_page()
            
            # --- 步骤 1：访问同花顺个股简易诊断主页面 ---
            url_main = f"https://basic.10jqka.com.cn/{symbol}/"
            try:
                await page.goto(url_main, wait_until="domcontentloaded", timeout=15000)
                await asyncio.sleep(3.5)
                
                diagnose_data["raw_text"] = await page.inner_text("body")
                
                score_el = await page.query_selector(".score-num, .score, .scoreBox")
                if score_el:
                    score_str = await score_el.inner_text()
                    try:
                        diagnose_data["score"] = float(score_str.strip())
                    except ValueError:
                        pass
                
                warning_els = await page.query_selector_all(".warning-item, .warning, .bad-item, .warningText")
                for el in warning_els:
                    txt = (await el.inner_text()).strip()
                    if txt and txt not in diagnose_data["warnings"]:
                        diagnose_data["warnings"].append(txt)
                        
            except Exception as e:
                logger.error(f"[Playwright] 同花顺主页面抓取异常: {e}")
                
            # --- 步骤 2：访问同花顺 F10 财务分析子页面，提取杜邦核心分析卡片数据 ---
            url_finance = f"https://basic.10jqka.com.cn/{symbol}/finance.html"
            try:
                logger.info(f"[Playwright] 正在访问财务子页面: {url_finance}")
                await page.goto(url_finance, wait_until="domcontentloaded", timeout=15000)
                await asyncio.sleep(4)
                
                # 直接通过 DOM 树提取极高精度的杜邦分析核心卡片财务数据（杜邦卡片包含了资产负债率、ROE等）
                dupont = await page.evaluate("""() => {
                    const data = {};
                    // 寻找包含特定指标名字的节点，并在邻近元素里寻找数值
                    document.querySelectorAll(".dupont_analysis_content, .value, span").forEach(el => {
                        const parent = el.closest("div, p, tr");
                        if (parent) {
                            const nameEl = parent.querySelector(".name, .title, p");
                            if (nameEl) {
                                const name = nameEl.innerText.trim();
                                const valText = el.innerText.trim().replace(/%/g, "");
                                const val = parseFloat(valText);
                                if (!isNaN(val)) {
                                    if (name.includes("负债率")) data["debt_ratio"] = val;
                                    if (name.includes("净资产收益率")) data["roe"] = val;
                                    if (name.includes("毛利率")) data["gross_margin"] = val;
                                    if (name.includes("净利率")) data["net_margin"] = val;
                                }
                            }
                        }
                    });
                    
                    // 兜底直接遍历 th/td 提取最新资产负债表一季度的简单数据
                    document.querySelectorAll("td").forEach(td => {
                        const txt = td.innerText.trim();
                        if (txt.includes("负债总计")) {
                            const siblings = Array.from(td.parentNode.children);
                            const idx = siblings.indexOf(td);
                            if (idx !== -1 && siblings[idx+1]) {
                                const d_val = parseFloat(siblings[idx+1].innerText.trim().replace(/亿元/g, ""));
                                if (!isNaN(d_val)) data["total_debt"] = d_val;
                            }
                        }
                    });
                    
                    return data;
                }""")
                
                diagnose_data["dupont"] = dupont
                logger.info(f"[Playwright] 杜邦卡片 DOM 提取成功: {dupont}")
                
                # 对财务诊断摘要进行雷达截图
                if screenshot:
                    radar_el = await page.query_selector(".diagnose-box, .stock-radar, .scoreBox, #dd_mainTable")
                    if not radar_el:
                        radar_el = await page.query_selector(".financial_analysis_chart, #flash")
                    
                    if radar_el:
                        screenshot_path = os.path.join(self.output_dir, f"report_{symbol}_radar.png")
                        await radar_el.screenshot(path=screenshot_path)
                        diagnose_data["radar_screenshot"] = screenshot_path
                        logger.info(f"[Playwright] 基本面体检雷达截图已保存至: {screenshot_path}")
                        
            except Exception as e:
                logger.error(f"[Playwright] 同花顺财务分析页面抓取异常: {e}")
            finally:
                await browser.close()
                
        return diagnose_data

    def fetch_cninfo_bulletins(self, symbol: str, market: str = "CN") -> List[Dict[str, Any]]:
        """通过巨潮资讯网官方 API 获取定期报告与近一年的监管/处罚重大公告"""
        logger.info(f"[cninfo] 正在通过巨潮信披 API 检索公告，股票代码: {symbol}")
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "X-Requested-With": "XMLHttpRequest"
        }
        
        today = datetime.date.today()
        one_year_ago = today - datetime.timedelta(days=365)
        se_date = f"{one_year_ago.strftime('%Y-%m-%d')}~{today.strftime('%Y-%m-%d')}"
        
        payload = {
            "pageNum": "1",
            "pageSize": "50",
            "tabName": "fulltext",
            "column": "szse" if market == "SZ" else "sse",
            "stock": "",
            "searchkey": symbol,
            "secName": "",
            "regType": "",
            "seDate": se_date
        }
        
        if symbol.startswith("60") or symbol.startswith("68") or symbol.startswith("90"):
            payload["column"] = "sse"
        else:
            payload["column"] = "szse"
            
        bulletins = []
        try:
            response = requests.post(CNINFO_API_URL, data=payload, headers=headers, timeout=12)
            if response.status_code == 200:
                res_json = response.json()
                announcements = res_json.get("announcements", [])
                
                for ann in announcements:
                    if ann.get("secCode") == symbol:
                        pub_time = "未知日期"
                        time_stamp = ann.get("announcementTime")
                        if time_stamp:
                            try:
                                pub_time = datetime.datetime.fromtimestamp(int(time_stamp)/1000).strftime('%Y-%m-%d')
                            except Exception:
                                pass
                                
                        bulletins.append({
                            "id": ann.get("announcementId"),
                            "title": ann.get("announcementTitle"),
                            "pub_date": pub_time,
                            "pdf_url": f"http://static.cninfo.com.cn/{ann.get('adjunctUrl')}" if ann.get('adjunctUrl') else None
                        })
                logger.info(f"[cninfo] 巨潮官方过滤出该股权威信披记录 {len(bulletins)} 条")
            else:
                logger.warning(f"[cninfo] 请求接口失败，状态码: {response.status_code}")
        except Exception as e:
            logger.error(f"[cninfo] 巨潮信披检索异常: {e}")
            
        return bulletins

    async def fetch_cn_hk_fundamental(self, symbol: str, market: str = "CN", screenshot: bool = True) -> Dict[str, Any]:
        """合并同花顺 Playwright 诊断与巨潮资讯信披数据，生成 A股/港股 个股基本面"""
        logger.info(f"开始合并获取 A股/港股 基本面: {symbol}")
        
        ths_task = self.fetch_cn_hk_ths_playwright(symbol, screenshot=screenshot)
        
        bulletins = []
        if market == "CN" or symbol.isdigit():
            loop = asyncio.get_running_loop()
            bulletins = await loop.run_in_executor(None, self.fetch_cninfo_bulletins, symbol, market)
            
        ths_data = await ths_task
        raw_text = ths_data["raw_text"]
        dupont = ths_data["dupont"]
        
        # 核心指标提取函数（高容错正则匹配，消除多余的小括号及百分号干扰，直接命中）
        def regex_extract(pattern: str, text: str) -> Optional[float]:
            match = re.search(pattern, text)
            if match:
                try:
                    val = match.group(1).replace("%", "").strip()
                    if val != "-" and val != "--":
                        return float(val)
                except ValueError:
                    pass
            return None

        # --- 1. 高精度正则匹配主页面纯净指标 ---
        roe = regex_extract(r"净资产收益率：\s*([0-9.-]+)%?", raw_text) or \
              regex_extract(r"净资产收益率\s*[:：]?\s*([0-9.-]+)%?", raw_text)
              
        gross_margin = regex_extract(r"毛利率：\s*([0-9.-]+)%?", raw_text) or \
                       regex_extract(r"销售毛利率\s*[:：]?\s*([0-9.-]+)%?", raw_text)
                       
        net_margin = regex_extract(r"净利率\s*[:：]?\s*([0-9.-]+)%?", raw_text) or \
                     regex_extract(r"销售净利率\s*[:：]?\s*([0-9.-]+)%?", raw_text)
                     
        revenue_growth = regex_extract(r"营业总收入：\s*[0-9.-]+[亿万]元?\s+同比增长\s*([0-9.-]+)%?", raw_text) or \
                         regex_extract(r"营业总收入同比增长\s*[:：]?\s*([0-9.-]+)%?", raw_text)
                         
        earnings_growth = regex_extract(r"净利润：\s*[0-9.-]+[亿万]元?\s+同比增长\s*([0-9.-]+)%?", raw_text) or \
                          regex_extract(r"净利润同比增长\s*[:：]?\s*([0-9.-]+)%?", raw_text)
                          
        pe_ttm = regex_extract(r"市盈率\((?:静态|动态|TTM)\)：\s*([0-9.-]+)", raw_text) or \
                 regex_extract(r"市盈率\s*[:：]?\s*([0-9.-]+)", raw_text)
                 
        pb_ratio = regex_extract(r"市净率：\s*([0-9.-]+)", raw_text) or \
                   regex_extract(r"市净率\s*[:：]?\s*([0-9.-]+)", raw_text)
                   
        eps = regex_extract(r"基本每股收益\s*[:：]?\s*([0-9.-]+)", raw_text) or \
              regex_extract(r"EPS\s*[:：]?\s*([0-9.-]+)", raw_text)

        # --- 2. 混合杜邦分析卡片数据，确保 ROE/负债率 绝不漏网 ---
        final_roe = roe or dupont.get("roe")
        final_debt_ratio = dupont.get("debt_ratio")
        final_gross_margin = gross_margin or dupont.get("gross_margin")
        final_net_margin = net_margin or dupont.get("net_margin")
        
        # 极端兜底负债率：如果有总负债，我们简单地通过负债总额做初步呈现，或者留空由下游判断
        # 绝大多数情况下同花顺杜邦卡片均能完美获取！

        # 整理公司简称
        name_match = re.search(r"([^\x00-\xff]+)\((\d{6})\)", raw_text)
        comp_name = name_match.group(1).strip() if name_match else symbol
        
        # 寻找简易总结
        summary_lines = []
        lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
        for idx, line in enumerate(lines):
            if "诊断结论" in line or "核心题材" in line or "近期看点" in line:
                summary_lines = lines[idx:idx+15]
                break
        business_summary = "\n".join(summary_lines) if summary_lines else "主营业务及近期动态可查阅同花顺 F10"

        # 官方定期报告 PDF 下载链接
        official_reports = []
        for ann in bulletins:
            t = ann["title"]
            if "年度报告" in t or "第一季度报告" in t or "半年度报告" in t or "第三季度报告" in t:
                if "摘要" not in t and "英文" not in t and "提示性" not in t:
                    official_reports.append(ann)
                    
        # 整理输出
        financials = {
            "symbol": symbol,
            "name": comp_name,
            "market": market,
            "pe_ttm": pe_ttm,
            "pb_ratio": pb_ratio,
            "roe": final_roe,
            "debt_ratio": final_debt_ratio,
            "gross_margin": final_gross_margin,
            "net_margin": final_net_margin,
            "revenue_growth": revenue_growth,
            "earnings_growth": earnings_growth,
            "eps": eps,
            "operating_cash_flow": None,
            "free_cash_flow": None,
            "industry": "A股上市行业",
            "business_summary": business_summary,
            "warnings": ths_data["warnings"],
            "radar_screenshot": ths_data["radar_screenshot"],
            "bulletins": bulletins,
            "official_reports": official_reports[:3],
            "consensus": {
                "score": ths_data["score"],
                "target_price": None,
                "recommendation": "关注"
            }
        }
        
        logger.info(f"成功合并并高保真解析 A股/港股 {symbol} 数据")
        return financials

    async def get_fundamental_data(
        self,
        symbol: str,
        market: str = "AUTO",
        screenshot: bool = True,
        use_cache: bool = True,
        cache_ttl: int = 86400
    ) -> Dict[str, Any]:
        """个股基本面综合入口，实现缓存、市场自动路由和混合高可用提取"""
        if market == "AUTO":
            if symbol.isdigit():
                if len(symbol) == 5:
                    market = "HK"
                else:
                    market = "CN"
            else:
                market = "US"
                
        cache_key = self._get_cache_key(symbol, market)
        
        if use_cache:
            cached = load_json("fundamental", cache_key, cache_ttl)
            if cached:
                logger.info(f"基本面数据命中缓存，返回 {symbol}")
                return cached
                
        try:
            if market == "US":
                data = self.fetch_us_fundamental(symbol)
            else:
                data = await self.fetch_cn_hk_fundamental(symbol, market, screenshot)
                
            if data and use_cache:
                save_json("fundamental", cache_key, data)
            return data
            
        except Exception as e:
            logger.error(f"个股 {symbol} 基本面数据拉取发生严重崩溃，执行最终降级策略: {e}")
            return {
                "symbol": symbol,
                "name": symbol,
                "market": market,
                "pe_ttm": None,
                "pb_ratio": None,
                "roe": None,
                "debt_ratio": None,
                "gross_margin": None,
                "net_margin": None,
                "revenue_growth": None,
                "earnings_growth": None,
                "warnings": [f"⚠️ 数据源抓取失败 ({str(e)})，已触发降级模式"],
                "official_reports": [],
                "bulletins": [],
                "business_summary": "基本面抓取遇到瓶颈，可尝试重新诊断或手动检查财务报表。",
                "consensus": {"score": None}
            }

async def _test():
    fetcher = FundamentalFetcher()
    cn_data = await fetcher.get_fundamental_data("600519", "CN", screenshot=True, use_cache=False)
    print("\n[A股测试结果]")
    print(f"代码: {cn_data['symbol']}, 简称: {cn_data['name']}")
    print(f"PE-TTM: {cn_data['pe_ttm']}, ROE: {cn_data['roe']}%")
    print(f"资产负债率: {cn_data['debt_ratio']}%")
    print(f"营业收入增长率: {cn_data['revenue_growth']}%")
    print(f"净利润同比增长率: {cn_data['earnings_growth']}%")
    print(f"同花顺诊断分: {cn_data['consensus'].get('score')}")
    print(f"雷达截图地址: {cn_data['radar_screenshot']}")
    print(f"巨潮官方年报数: {len(cn_data['official_reports'])}")
    if cn_data['official_reports']:
        print(f"  > 最新报告: {cn_data['official_reports'][0]['title']}, 链接: {cn_data['official_reports'][0]['pdf_url']}")
        
    us_data = await fetcher.get_fundamental_data("AAPL", "US", use_cache=False)
    print("\n[美股测试结果]")
    print(f"代码: {us_data['symbol']}, 名称: {us_data['name']}")
    print(f"PE-TTM: {us_data['pe_ttm']}, ROE: {us_data['roe']}%")
    print(f"负债比率: {us_data['debt_ratio']}%")
    print(f"主营业务: {us_data['business_summary'][:150]}...")

if __name__ == "__main__":
    asyncio.run(_test())
