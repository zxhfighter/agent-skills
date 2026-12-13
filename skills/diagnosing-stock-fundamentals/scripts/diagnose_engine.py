#!/usr/bin/env python3
"""
基本面诊断引擎 - diagnosing-stock-fundamentals
执行五维雷达模型打分（盈利能力、债务安全、成长质量、估值水位、运营效率）与巨潮权威合规排雷。
"""

import logging
from typing import Dict, Any, List

logger = logging.getLogger("diagnose_engine")

# 爆雷违规词黑名单（CNINFO 重大风险公告匹配）
RISK_KEYWORDS = [
    "立案调查", "立案", "监管处罚", "通报批评", "公开谴责", "行政处罚", 
    "财务造假", "虚假陈述", "违规担保", "终止上市", "退市风险"
]

class FundamentalDiagnoseEngine:
    """基本面多维打分与合规排雷规则引擎"""
    
    @staticmethod
    def diagnose(data: Dict[str, Any]) -> Dict[str, Any]:
        """执行个股基本面体检与打分"""
        symbol = data["symbol"]
        name = data["name"]
        market = data["market"]
        
        logger.info(f"开始执行基本面规则诊断: {name} ({symbol})")
        
        # 初始五维雷达分值 (范围: -1 ~ +1)
        scores = {
            "profitability": 0.0,
            "safety": 0.0,
            "growth": 0.0,
            "valuation": 0.0,
            "efficiency": 0.0
        }
        
        reasons = []
        warnings = list(data.get("warnings", []))
        
        # --- 维度 1：盈利能力 (Profitability) ---
        roe = data.get("roe")
        gross_margin = data.get("gross_margin")
        net_margin = data.get("net_margin")
        
        if roe is not None:
            if roe >= 15.0:
                scores["profitability"] += 0.6
                reasons.append(f"🟢 盈利极佳：最新 ROE 为 {roe}%，企业具备一流的赚钱效率")
            elif roe >= 8.0:
                scores["profitability"] += 0.2
                reasons.append(f"🟢 盈利合格：最新 ROE 为 {roe}%，回报率处于中等水平")
            else:
                scores["profitability"] -= 0.6
                reasons.append(f"🔴 盈利疲软：最新 ROE 仅 {roe}%，资产回报率偏低")
                
        if gross_margin is not None:
            if gross_margin >= 40.0:
                scores["profitability"] += 0.4
                reasons.append(f"🟢 毛利优异：毛利率高达 {gross_margin}%，议价权与行业壁垒深厚")
            elif gross_margin < 15.0:
                scores["profitability"] -= 0.4
                reasons.append(f"🔴 利润微薄：毛利率仅 {gross_margin}%，属于低毛利代工或激烈竞争行业")
                
        # 归一化限制
        scores["profitability"] = max(-1.0, min(1.0, round(scores["profitability"], 2)))

        # --- 维度 2：债务安全 (Solvency / Safety) ---
        debt_ratio = data.get("debt_ratio")
        
        if debt_ratio is not None:
            if debt_ratio > 75.0:
                scores["safety"] -= 0.8
                warnings.append(f"高杠杆预警：资产负债率高达 {debt_ratio}%，债务杠杆过重")
                reasons.append(f"🔴 负债深重：负债率 {debt_ratio}% 极高，面临较大的潜在偿债利息压力")
            elif debt_ratio < 40.0:
                scores["safety"] += 0.8
                reasons.append(f"🟢 财务极其稳健：资产负债率仅 {debt_ratio}%，安全边际极高")
            else:
                scores["safety"] += 0.2
                reasons.append(f"🟢 负债合理：资产负债率 {debt_ratio}%，处于行业健康的温和杠杆水平")
        else:
            # 美股/其他市场缺负债率时温和评分
            scores["safety"] = 0.0

        # --- 维度 3：成长质量 (Growth Quality) ---
        rev_growth = data.get("revenue_growth")
        ear_growth = data.get("earnings_growth")
        
        if rev_growth is not None:
            if rev_growth >= 15.0:
                scores["growth"] += 0.5
                reasons.append(f"🟢 营收高增：最新营业收入同比增长 {rev_growth}%，业务扩张势头迅猛")
            elif rev_growth < 0.0:
                scores["growth"] -= 0.5
                reasons.append(f"🔴 营收萎缩：营收同比增长为负 ({rev_growth}%)，警惕主营业务规模收缩")
                
        if ear_growth is not None:
            if ear_growth >= 20.0:
                scores["growth"] += 0.5
                reasons.append(f"🟢 利润爆发：最新净利润同比增长 {ear_growth}%，成长动能强劲")
            elif ear_growth < -15.0:
                scores["growth"] -= 0.5
                reasons.append(f"🔴 利润滑坡：利润同比增长严重下滑 ({ear_growth}%)，盈利质量承压")
                
        scores["growth"] = max(-1.0, min(1.0, round(scores["growth"], 2)))

        # --- 维度 4：估值水位 (Valuation) ---
        pe_ttm = data.get("pe_ttm")
        pb_ratio = data.get("pb_ratio")
        
        if pe_ttm is not None:
            # 简化版大盘估值中位数对比 (硬规则)
            if pe_ttm < 12.0 and pe_ttm > 0:
                scores["valuation"] += 0.6
                reasons.append(f"🟢 绝对低估：PE(TTM) 仅 {pe_ttm} 倍，处于低市盈率安全水位")
            elif pe_ttm > 65.0:
                scores["valuation"] -= 0.8
                warnings.append(f"高市盈率风险：PE(TTM) 达 {pe_ttm} 倍，高成长预期已被透支")
                reasons.append(f"🔴 估值泡沫：市盈率达 {pe_ttm} 倍处于极高位，警惕高估值杀估值风险")
            else:
                scores["valuation"] += 0.1
                reasons.append(f"🟢 估值适中：市盈率 {pe_ttm} 倍，属于中等合理估值区间")
                
        if pb_ratio is not None:
            if pb_ratio < 1.2 and pb_ratio > 0:
                scores["valuation"] += 0.4
                reasons.append(f"🟢 破净边缘：市净率仅 {pb_ratio} 倍，资产极度廉价")
            elif pb_ratio > 8.0:
                scores["valuation"] -= 0.4
                reasons.append(f"🔴 溢价过高：市净率高达 {pb_ratio} 倍，账面资产溢价极高")
                
        scores["valuation"] = max(-1.0, min(1.0, round(scores["valuation"], 2)))

        # --- 维度 5：运营效率 (Efficiency) ---
        # 默认温和评分，若未来拿到周转天数做进一步细化
        scores["efficiency"] = 0.2
        
        # 检查同花顺自带的负面警告异动项
        for warn in data.get("warnings", []):
            if "存货" in warn or "周转" in warn or "压货" in warn:
                scores["efficiency"] -= 0.5
                reasons.append(f"🔴 运营隐患：同花顺体检提示“{warn}”")
                
        scores["efficiency"] = max(-1.0, min(1.0, round(scores["efficiency"], 2)))

        # =====================================================================
        # 🚨 终极安全防线：巨潮资讯网官方合规排雷 (一票否决暴雷爆雷机制)
        # =====================================================================
        is_exploded = False
        exploding_announcements = []
        
        for ann in data.get("bulletins", []):
            title = ann.get("title", "")
            for kw in RISK_KEYWORDS:
                if kw in title:
                    is_exploded = True
                    exploding_announcements.append(ann)
                    break
                    
        # 综合打分换算 (将五维雷达 -1 ~ +1 转换为总分 -5 ~ +5 分值)
        # 各维度总和 (-5 ~ +5)
        raw_total_score = sum(scores.values())
        total_score = round(raw_total_score, 1)
        
        # 评级等级映射
        if total_score >= 3.0:
            rating = "🏆 卓越 (Excellent)"
            advice = "💡 企业基本面极其优异，核心壁垒深厚，是中长期建仓或持有的黄金标的。"
        elif total_score >= 1.0:
            rating = "👍 优秀 (Good)"
            advice = "💡 企业健康度良好，盈利稳定且负债合理，具备较好的投资性价比。"
        elif total_score >= -1.0:
            rating = "😐 平庸 (Average)"
            advice = "💡 基本面表现中规中矩，无明显亮点或有轻微成长滑坡，建议观望或控制持仓仓位。"
        elif total_score >= -3.0:
            rating = "👎 恶化 (Poor)"
            advice = "💡 基本面明显转恶，营收或利润大幅滑坡，高估值与高负债共存，建议逐步裁撤。"
        else:
            rating = "💀 极差 (Hazardous)"
            advice = "💡 基本面处于严重危机，财务极度不健康，面临债务违约风险，建议绝对回避。"

        # 如果触发一票否决暴雷排雷
        if is_exploded:
            total_score = -5.0
            rating = "🚨 高危暴雷 (ST级/极度危险)"
            advice = "❌ 触发巨潮官方一票否决排雷！最近 12 个月内披露了重大违规/立案调查监管公告，请务必清仓或绝对回避！"
            
            reasons.insert(0, "🚨 [官方暴雷警报] 巨潮资讯网检测到该公司处于立案调查或面临重大违规处罚！")
            for idx, ann in enumerate(exploding_announcements[:3]):
                warnings.append(f"致死性信披: {ann['pub_date']} - {ann['title']}")
                reasons.append(f"  ↳ 监管披露: {ann['pub_date']} - {ann['title']} (PDF链接: {ann['pdf_url']})")

        # 封装类型安全且结构一致的数据合同
        diagnose_report = {
            "symbol": symbol,
            "name": name,
            "market": market,
            "score": total_score,
            "rating": rating,
            "advice": advice,
            "radar_scores": {
                "profitability": round((scores["profitability"] + 1) * 2.5, 2), # 映射到 0-5 分制以便 ECharts 雷达图渲染
                "safety": round((scores["safety"] + 1) * 2.5, 2),
                "growth": round((scores["growth"] + 1) * 2.5, 2),
                "valuation": round((scores["valuation"] + 1) * 2.5, 2),
                "efficiency": round((scores["efficiency"] + 1) * 2.5, 2)
            },
            "reasons": reasons,
            "warnings": warnings,
            "is_exploded": is_exploded,
            "official_reports": data.get("official_reports", [])
        }
        
        logger.info(f"个股 {name} 基本面规则诊断完成，得分: {total_score}, 评级: {rating}")
        return diagnose_report

# 简单测试入口
if __name__ == "__main__":
    # 测试常规打分
    test_data = {
        "symbol": "600519",
        "name": "贵州茅台",
        "market": "CN",
        "roe": 30.5,
        "debt_ratio": 12.5,
        "gross_margin": 91.2,
        "net_margin": 52.0,
        "revenue_growth": 18.0,
        "earnings_growth": 19.5,
        "pe_ttm": 28.5,
        "pb_ratio": 9.2,
        "warnings": [],
        "bulletins": []
    }
    rep = FundamentalDiagnoseEngine.diagnose(test_data)
    print(f"得分: {rep['score']}, 评级: {rep['rating']}")
    
    # 测试暴雷排雷
    test_exploded = {
        "symbol": "000001",
        "name": "某高危股",
        "market": "CN",
        "bulletins": [
            {
                "title": "关于收到中国证监会立案告知书的公告",
                "pub_date": "2026-05-20",
                "pdf_url": "http://example.com/pdf"
            }
        ]
    }
    rep_exp = FundamentalDiagnoseEngine.diagnose(test_exploded)
    print(f"暴雷得分: {rep_exp['score']}, 评级: {rep_exp['rating']}")
