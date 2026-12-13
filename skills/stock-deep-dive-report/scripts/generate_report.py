#!/usr/bin/env python3
"""
股票深度报告生成器

负责生成机构级股票深度投研报告，包含公司概况、基本面分析、技术面可视化等。
"""

import json
import os
import sys
import argparse
import html
import logging
from datetime import datetime
from html.parser import HTMLParser
from typing import Optional, Dict, Any, List

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))

from invest_core.data_utils.kline_loader import load_kline_from_file as core_load_kline_from_file

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ReportGenerationError(Exception):
    """报告生成错误基类"""
    pass


class DataValidationError(ReportGenerationError):
    """数据验证错误"""
    pass


class TemplateError(ReportGenerationError):
    """模板错误"""
    pass


class SafeHTMLFragmentParser(HTMLParser):
    ALLOWED_TAGS = {
        'div': {'class'},
        'p': {'class'},
        'ul': {'class'},
        'ol': {'class'},
        'li': {'class'},
        'span': {'class'},
        'strong': set(),
        'em': set(),
        'b': set(),
        'i': set(),
        'br': set(),
        'a': {'href', 'target', 'rel', 'class'}
    }
    BLOCKED_TAGS = {'script', 'style'}
    VOID_TAGS = {'br'}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.parts: List[str] = []
        self.blocked_depth = 0

    def handle_starttag(self, tag: str, attrs: List[tuple]) -> None:
        if self.blocked_depth > 0:
            if tag in self.BLOCKED_TAGS:
                self.blocked_depth += 1
            return
        if tag in self.BLOCKED_TAGS:
            self.blocked_depth = 1
            return
        if tag not in self.ALLOWED_TAGS:
            return
        sanitized_attrs = self._sanitize_attrs(tag, attrs)
        attr_text = ''.join(f' {name}="{value}"' for name, value in sanitized_attrs)
        if tag in self.VOID_TAGS:
            self.parts.append(f"<{tag}{attr_text}>")
            return
        self.parts.append(f"<{tag}{attr_text}>")

    def handle_startendtag(self, tag: str, attrs: List[tuple]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if self.blocked_depth > 0:
            if tag in self.BLOCKED_TAGS:
                self.blocked_depth -= 1
            return
        if tag in self.ALLOWED_TAGS and tag not in self.VOID_TAGS:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if self.blocked_depth == 0:
            self.parts.append(html.escape(data))

    def handle_entityref(self, name: str) -> None:
        if self.blocked_depth == 0:
            self.parts.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if self.blocked_depth == 0:
            self.parts.append(f"&#{name};")

    def get_html(self) -> str:
        return ''.join(self.parts)

    def _sanitize_attrs(self, tag: str, attrs: List[tuple]) -> List[tuple]:
        allowed = self.ALLOWED_TAGS[tag]
        sanitized = []
        for name, value in attrs:
            if name not in allowed or value is None:
                continue
            if tag == 'a' and name == 'href':
                href = value.strip()
                if not href.startswith(('http://', 'https://')):
                    continue
                sanitized.append((name, html.escape(href, quote=True)))
                continue
            if tag == 'a' and name == 'target':
                if value != '_blank':
                    continue
                sanitized.append((name, '_blank'))
                continue
            if tag == 'a' and name == 'rel':
                sanitized.append((name, 'noopener noreferrer'))
                continue
            sanitized.append((name, html.escape(value, quote=True)))
        return sanitized


class DataValidator:
    """数据验证器"""

    REQUIRED_KLINE_FIELDS = {'Date', 'Open', 'Close', 'High', 'Low', 'Volume'}

    @classmethod
    def validate_kline_data(cls, data: Any) -> bool:
        """验证 K线数据格式"""
        if not isinstance(data, list):
            logger.error(f"K线数据必须是列表，实际: {type(data)}")
            return False

        if not data:
            logger.error("K线数据为空")
            return False

        for i, row in enumerate(data):
            if not isinstance(row, dict):
                logger.error(f"K线第 {i} 行不是字典: {type(row)}")
                return False

            missing = cls.REQUIRED_KLINE_FIELDS - set(row.keys())
            if missing:
                logger.error(f"K线第 {i} 行缺少字段: {missing}")
                return False

            try:
                float(row['Open'])
                float(row['Close'])
                float(row['High'])
                float(row['Low'])
                float(row['Volume'])
            except (ValueError, TypeError) as e:
                logger.error(f"K线第 {i} 行数值转换失败: {e}")
                return False

        logger.info(f"K线数据验证通过，共 {len(data)} 条")
        return True

    @classmethod
    def validate_analysis_data(cls, data: Dict[str, Any]) -> List[str]:
        """验证分析数据，返回错误列表"""
        errors = []
        required_fields = [
            'business_model', 'competitive_advantage', 'financial_analysis',
            'technical_analysis', 'news_items', 'risks', 'recommendation'
        ]

        for field in required_fields:
            if field not in data or not data[field]:
                errors.append(f"缺少必需字段: {field}")

        return errors


def safe_html_escape(text: Any) -> str:
    """安全 HTML 转义"""
    if text is None:
        return ""
    return html.escape(str(text))


def safe_html_fragment(text: Any, fallback_html: str) -> str:
    """安全 HTML 片段清洗，仅保留有限标签"""
    if text is None or text == "":
        text = fallback_html
    elif isinstance(text, (list, tuple)):
        # 升级：直接拼接各个富 HTML 片段，统一交由后置的 SafeHTMLFragmentParser 白名单规则清洗，防止 html.escape 粗暴转义
        text = ''.join(str(item) for item in text)
    elif not isinstance(text, str):
        text = str(text)

    parser = SafeHTMLFragmentParser()
    parser.feed(text)
    parser.close()
    return parser.get_html()


def safe_json_escape(text: Any) -> str:
    """JSON 数据安全处理（不转义，保留原始格式）"""
    if text is None:
        return "[]"
    if isinstance(text, str):
        return text
    return json.dumps(text, ensure_ascii=False)


def resolve_path(path_value: Optional[str], base_dir: str) -> Optional[str]:
    if not path_value:
        return None
    if os.path.isabs(path_value):
        return path_value
    return os.path.normpath(os.path.join(base_dir, path_value))

def load_template(template_path: str) -> Optional[str]:
    """加载 HTML 模板"""
    try:
        with open(template_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        logger.error(f"模板文件不存在: {template_path}")
        return None
    except Exception as e:
        logger.error(f"加载模板失败: {e}")
        return None


def build_report_payload(
    config: Dict[str, Any],
    *,
    output_path: str,
    template_path: str,
    kline_path: str,
    kline_data: List[Dict[str, Any]],
    analysis_data: Dict[str, Any],
    validation_errors: List[str],
) -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "meta": {
            "symbol": config.get("symbol", "N/A"),
            "name": config.get("name", "N/A"),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "template_path": template_path,
        },
        "summary": {
            "kline_row_count": len(kline_data),
            "analysis_field_count": len(analysis_data),
            "allow_incomplete_analysis": bool(config.get("allow_incomplete_analysis", False)),
            "validation_errors": validation_errors,
        },
        "artifacts": {
            "html_report_path": output_path,
            "kline_json_path": kline_path,
        },
        "analysis": {
            "recommendation": analysis_data.get("recommendation", "持有"),
            "target_price": analysis_data.get("target_price", "N/A"),
            "stop_loss": analysis_data.get("stop_loss", "N/A"),
            "summary_logic": analysis_data.get("summary_logic", "暂无总结"),
        },
    }


def render_json_channel(payload: Dict[str, Any]) -> None:
    print("## JSON")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def format_price_range(val: Any) -> str:
    if val is None:
        return "N/A"
    if isinstance(val, (list, tuple)):
        if len(val) == 2:
            try:
                v0 = float(val[0])
                v1 = float(val[1])
                return f"{v0:.2f} - {v1:.2f} 元"
            except (ValueError, TypeError):
                return f"{val[0]} - {val[1]} 元"
        elif len(val) == 1:
            try:
                v0 = float(val[0])
                return f"{v0:.2f} 元"
            except (ValueError, TypeError):
                return f"{val[0]} 元"
        elif len(val) == 0:
            return "N/A"
    try:
        fval = float(val)
        return f"{fval:.2f} 元"
    except (ValueError, TypeError):
        return str(val)


def build_technical_strategy_widget(tech_strat: Dict[str, Any], is_exploded: bool) -> str:
    if not tech_strat:
        return """
        <p class="text-slate-400 text-xs uppercase font-black mb-4">核心逻辑与盈亏比</p>
        <p class="text-2xl font-serif leading-relaxed italic mb-8">"__REPORT_SUMMARY_LOGIC__"</p>
        """

    summary = tech_strat.get("summary", {})
    decision = summary.get("decision", "watch")
    matched_count = summary.get("matched_count", 0)
    risk_reward = summary.get("risk_reward", 1.0)
    entry_range = summary.get("entry_range")
    stop_loss_range = summary.get("stop_loss_range")
    target_range = summary.get("target_range")
    
    meta = tech_strat.get("meta", {})
    records = meta.get("records", 120)
    templates = meta.get("templates", [])
    total_templates = len(templates) or 13

    # ST warning overrides everything
    if is_exploded:
        decision = "sell"
        risk_reward = 0.0

    DECISION_BADGES = {
        "buy": '<span class="bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 px-3 py-1 rounded-md text-sm font-black">买入 (BUY)</span>',
        "sell": '<span class="bg-rose-500/20 text-rose-300 border border-rose-500/30 px-3 py-1 rounded-md text-sm font-black">卖出 (SELL)</span>',
        "hold": '<span class="bg-blue-500/20 text-blue-300 border border-blue-500/30 px-3 py-1 rounded-md text-sm font-black">持有 (HOLD)</span>',
        "watch": '<span class="bg-amber-500/20 text-amber-300 border border-amber-500/30 px-3 py-1 rounded-md text-sm font-black">观望 (WATCH)</span>'
    }
    decision_badge = DECISION_BADGES.get(decision, DECISION_BADGES["watch"])

    # Progress bar for risk reward
    bar_width = min(100.0, max(0.0, (risk_reward / 3.0) * 100))
    if risk_reward >= 1.5:
        bar_color = "bg-emerald-500"
    elif risk_reward >= 1.0:
        bar_color = "bg-amber-500"
    else:
        bar_color = "bg-rose-500"

    STRATEGY_NAMES_CN = {
        "strategy-520-pullback": "MA5-20均线回踩策略",
        "double-bottom-breakout": "经典双底突破策略",
        "double-top-breakdown": "经典双顶破位策略",
        "macd-bullish-divergence": "MACD指标底背离策略",
        "macd-bearish-divergence": "MACD指标顶背离策略",
        "volume-breakout": "放量突破量比共振",
        "volume-stagnation": "高位放量滞涨预警",
        "low-volume-pullback": "缩量回踩支撑确认",
        "platform-breakout": "箱体平台放量突破",
        "low-volume-new-high": "缩量新高(背离警示)",
        "hammer-reversal": "底部锤子线反转信号",
        "support-breakdown": "关键支撑破位防线",
        "bullish-engulfing-reversal": "底部阳包阴吞没反转"
    }

    matches_html = ""
    matches = tech_strat.get("matches", [])
    
    if is_exploded:
        matches_html = """
        <div class="p-3 bg-red-950/40 rounded-lg border border-red-500/30 flex items-start space-x-3">
            <span class="bg-rose-500/20 text-rose-300 border border-rose-500/30 text-xs font-black px-2 py-0.5 rounded shrink-0">高危回避</span>
            <div>
                <h4 class="font-bold text-sm text-red-200">巨潮合规排雷一票否决启动</h4>
                <p class="text-xs text-red-400 mt-1 leading-relaxed">由于公司基本面存在致死性立案调查或违规爆雷风险，量化技术面策略强行切换至一票否决避险模式，技术指标再好也绝不参与。</p>
            </div>
        </div>
        """
    elif not matches or matched_count == 0:
        matches_html = """
        <div class="p-3 bg-slate-800/25 rounded-lg border border-slate-700/30 text-center">
            <p class="text-xs text-slate-400">🔍 未触发特定的量化突破/回踩技术策略模板</p>
            <p class="text-xs text-slate-500 mt-1">目前属于常规震荡整理趋势，无强烈多空共振指向。</p>
        </div>
        """
    else:
        for idx, item in enumerate(matches):
            if not item.get("matched", False):
                continue
            bias = item.get("bias", "watch")
            reason = item.get("reason", "未提供细节")
            template_id = item.get("template", "unknown")
            strategy_name_cn = STRATEGY_NAMES_CN.get(template_id, template_id)
            
            if bias == "buy":
                bias_badge_class = "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                bias_text = "看多"
            elif bias == "sell":
                bias_badge_class = "bg-rose-500/20 text-rose-300 border border-rose-500/30"
                bias_text = "看空"
            else:
                bias_badge_class = "bg-slate-700 text-slate-300 border border-slate-600"
                bias_text = "中性"

            matches_html += f"""
            <div class="p-3 bg-slate-800/25 rounded-lg border border-slate-700/30 flex items-start space-x-3 mb-2">
                <span class="{bias_badge_class} text-xs font-black px-2 py-0.5 rounded shrink-0">{bias_text}</span>
                <div class="flex-1">
                    <h4 class="font-bold text-sm text-slate-200">{html.escape(strategy_name_cn)} <span class="text-slate-500 font-mono text-xs">({html.escape(template_id)})</span></h4>
                    <p class="text-xs text-slate-400 mt-1 leading-relaxed">{html.escape(reason)}</p>
                </div>
            </div>
            """

    entry_range_str = format_price_range(entry_range)
    
    widget_html = f"""
    <div class="space-y-6 w-full">
        <div class="flex items-center justify-between">
            <div class="flex items-center space-x-2">
                <span class="text-xs bg-blue-500/20 text-blue-300 border border-blue-500/30 px-2.5 py-1 rounded-full font-black">QUANT ENGINE</span>
                <h3 class="text-lg font-black text-white">量化技术策略引擎决策</h3>
            </div>
            <span class="text-xs text-slate-400">基于近 {records} 交易日 K 线数据运算</span>
        </div>

        <!-- 决策倾向 & 盈亏比看板 -->
        <div class="grid grid-cols-2 gap-4 bg-slate-800/40 p-4 rounded-xl border border-slate-700/50">
            <div>
                <p class="text-slate-400 text-xs font-bold mb-1">量化决策方向</p>
                <div class="flex items-center space-x-2">
                    {decision_badge}
                    <span class="text-slate-300 text-xs">(共振度: {matched_count}/{total_templates})</span>
                </div>
            </div>
            <div>
                <p class="text-slate-400 text-xs font-bold mb-1">量化风险收益比 (盈亏比)</p>
                <div class="flex items-center space-x-3">
                    <span class="text-2xl font-black text-amber-400">{risk_reward:.2f}</span>
                    <div class="flex-1 bg-slate-700 h-2.5 rounded-full overflow-hidden">
                        <div class="{bar_color} h-full" style="width: {bar_width}%"></div>
                    </div>
                </div>
            </div>
        </div>

        <!-- 建议入场区间 -->
        <div class="bg-slate-800/25 p-3 rounded-lg border border-slate-700/30 flex justify-between items-center">
            <span class="text-slate-400 text-xs font-bold">量化推荐最佳入场区间</span>
            <span class="text-emerald-400 font-bold text-sm">{entry_range_str}</span>
        </div>

        <!-- 命中策略列表 -->
        <div>
            <p class="text-slate-400 text-xs uppercase font-black mb-3">共振命中的量化策略模板</p>
            <div class="space-y-1">
                {matches_html}
            </div>
        </div>

        <!-- 大模型核心投资逻辑 -->
        <div class="mt-4 pt-4 border-t border-slate-800">
            <p class="text-slate-400 text-xs uppercase font-black mb-2">大模型深度逻辑阐述</p>
            <p class="text-base font-serif leading-relaxed italic text-slate-300">"__REPORT_SUMMARY_LOGIC__"</p>
        </div>
    </div>
    """
    return widget_html


def load_portfolio_data(portfolio_path: str) -> Optional[Dict[str, Any]]:
    if not portfolio_path or not os.path.exists(portfolio_path):
        return None
    try:
        with open(portfolio_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"加载持仓数据失败: {e}")
        return None


def generate_report_bundle(config: Dict[str, Any], config_dir: Optional[str] = None) -> Optional[Dict[str, Any]]:
    logger.info(f"开始生成报告: {config.get('symbol', 'UNKNOWN')}")

    base_dir = config_dir or os.getcwd()
    kline_path = resolve_path(config.get('kline_json_path'), base_dir)
    if not kline_path:
        logger.error("缺少 K线数据文件路径")
        return None

    kline_data = core_load_kline_from_file(kline_path)
    if not kline_data:
        logger.error("K线数据加载失败，尝试使用降级模式")
        kline_data = []

    template_path = resolve_path(
        config.get('template_path', os.path.join(SCRIPT_DIR, '../templates/report_template_v2.html')),
        base_dir
    )
    html_template = load_template(template_path)
    if not html_template:
        logger.error("模板加载失败")
        return None

    analysis_data = config.get('analysis_data', {})
    allow_incomplete_analysis = bool(config.get('allow_incomplete_analysis', False))

    validation_errors = DataValidator.validate_analysis_data(analysis_data)
    if validation_errors:
        for err in validation_errors:
            logger.error(f"分析数据校验失败: {err}")
        if not allow_incomplete_analysis:
            logger.error("分析数据不完整，已终止报告生成")
            return None
        logger.warning("分析数据不完整，继续以降级模式生成报告")

    # --- 升级：引入诊断体检及巨潮排雷子组件 ---
    diagnosis = analysis_data.get("fundamental_diagnosis", {})
    cninfo_warning_html = ""
    radar_scores_json = "[]"
    score_badge_str = "暂无评分 (降级模式)"

    if diagnosis:
        # 1. 组装巨潮排雷警告
        is_exploded = diagnosis.get("is_exploded", False)
        if is_exploded:
            warnings_list = ""
            # 获取致死性监管信披条目
            exploding_announcements = []
            for ann in diagnosis.get("warnings", []):
                if "致死性信披" in ann or "监管" in ann:
                    exploding_announcements.append(ann)
            if not exploding_announcements:
                # 备用从 reasons/warnings 抓取
                exploding_announcements = [w for w in diagnosis.get("warnings", [])]
                
            for ann in exploding_announcements[:3]:
                warnings_list += f"<li class='text-red-900 font-medium'>{html.escape(ann)}</li>"
            if not warnings_list:
                warnings_list = "<li class='text-red-900 font-medium'>已触发重大合规立案调查或处罚，请参考官方公告。</li>"

            cninfo_warning_html = f"""
            <div class="bg-red-50 border-l-8 border-red-600 p-6 rounded-2xl mb-8 shadow-sm">
                <h3 class="text-2xl font-black text-red-800 mb-3 flex items-center">
                    <span class="mr-2">🚨</span>重大合规风险警示：高危暴雷ST级股 (一票否决)
                </h3>
                <p class="text-red-700 leading-relaxed font-bold mb-4">
                    【官方警告】巨潮资讯网权威检索到该公司在最近 12 个月内处于证监会立案调查或面临重大违规监管处罚状态！请务必清仓或回避！
                </p>
                <ul class="list-disc pl-5 text-red-800 space-y-2">
                    {warnings_list}
                </ul>
            </div>
            """
        else:
            cninfo_warning_html = """
            <div class="bg-emerald-50 border border-emerald-200 p-4 rounded-xl mb-8 flex items-center justify-between shadow-sm">
                <div class="flex items-center space-x-3">
                    <span class="text-2xl">🟢</span>
                    <div>
                        <p class="text-emerald-900 font-bold text-lg">巨潮官方合规排雷审计：通过</p>
                        <p class="text-emerald-700 text-sm">最近 12 个月内未检索到任何立案调查或重大违规监管处罚公告，信息披露与合规风险健康度极高。</p>
                    </div>
                </div>
                <span class="bg-emerald-100 text-emerald-800 text-xs font-black px-3 py-1.5 rounded-full">风控评级: 安全 (PASS)</span>
            </div>
            """
            
        # 2. 组装雷达图得分 (映射顺序: 盈利、安全、成长、估值、效率)
        radar = diagnosis.get("radar_scores", {})
        if radar:
            scores_array = [
                radar.get("profitability", 0.0),
                radar.get("safety", 0.0),
                radar.get("growth", 0.0),
                radar.get("valuation", 0.0),
                radar.get("efficiency", 0.0)
            ]
            radar_scores_json = json.dumps(scores_array)
            
        # 3. 组装评级徽章
        score_badge_str = f"{diagnosis.get('score', 0.0)} 分 / {diagnosis.get('rating', '中性')}"

    # 对 ROE / PE / PB 数据从诊断结果中自动进行兜底填充以增强容错性
    pe_val = analysis_data.get('pe_ttm') or (str(diagnosis.get('pe_ttm')) if diagnosis.get('pe_ttm') else 'N/A')
    pb_val = analysis_data.get('pb_ratio') or (str(diagnosis.get('pb_ratio')) if diagnosis.get('pb_ratio') else 'N/A')
    roe_val = analysis_data.get('roe_5y') or (f"{diagnosis.get('roe')}%" if diagnosis.get('roe') else 'N/A')

    # 4. 策略分析与决策建议覆盖
    tech_strat = analysis_data.get("technical_strategy", {})
    is_exploded = diagnosis.get("is_exploded", False) if diagnosis else False

    recommendation_val = analysis_data.get("recommendation", "持有")
    entry_price_val = analysis_data.get("entry_price") or analysis_data.get("entry_range") or "N/A"
    target_price_val = analysis_data.get("target_price", "N/A")
    stop_loss_val = analysis_data.get("stop_loss", "N/A")

    if tech_strat:
        summary = tech_strat.get("summary", {})
        decision = summary.get("decision", "watch")
        entry_range = summary.get("entry_range")
        target_range = summary.get("target_range")
        stop_loss_range = summary.get("stop_loss_range")
        
        DECISION_TRANSLATIONS = {
            "buy": "👍 建议买入 (Buy)",
            "sell": "👎 建议卖出 (Sell)",
            "hold": "🔄 建议持有 (Hold)",
            "watch": "👀 建议观望 (Watch)"
        }
        recommendation_val = DECISION_TRANSLATIONS.get(decision, "👀 建议观望 (Watch)")
        entry_price_val = format_price_range(entry_range)
        target_price_val = format_price_range(target_range)
        stop_loss_val = format_price_range(stop_loss_range)

    # 巨潮一票否决安全规则
    if is_exploded:
        recommendation_val = "🚫 高危绝对回避 (ST警告)"
        entry_price_val = "不建议介入"
        target_price_val = "不建议介入 / 避险"
        stop_loss_val = "立即离场 / 清仓"

    technical_strategy_widget_html = build_technical_strategy_widget(tech_strat, is_exploded)

    # 5. 持仓会诊与对账建议生成
    portfolio_path = resolve_path(config.get('portfolio_json_path'), base_dir)
    if not portfolio_path:
        invest_dir = os.path.expanduser(os.environ.get("INVEST_DATA_DIR", "~/.local/share/agent-skills/invest"))
        portfolio_path = os.path.join(invest_dir, "portfolio.json")

    portfolio_data = load_portfolio_data(portfolio_path)
    portfolio_advice_html = ""

    symbol = config.get("symbol", "")
    clean_symbol = "".join(filter(str.isdigit, symbol)) or symbol

    holding_item = None
    if portfolio_data and "holdings" in portfolio_data:
        for item in portfolio_data["holdings"]:
            item_code = "".join(filter(str.isdigit, item.get("证券代码", ""))) or item.get("证券代码", "")
            if item_code == clean_symbol:
                holding_item = item
                break

    close_price = 0.0
    if kline_data:
        try:
            close_price = float(kline_data[-1]["Close"])
        except (ValueError, TypeError, KeyError):
            pass

    if holding_item:
        shares = holding_item.get("持仓数量", 0)
        cost = holding_item.get("成本价", 0.0)
        user_stop_loss = holding_item.get("stop_loss", None)
        
        pnl_amount = (close_price - cost) * shares if close_price > 0 else 0.0
        pnl_percent = ((close_price - cost) / cost * 100) if cost != 0 and close_price > 0 else 0.0
        
        pnl_color = "text-emerald-600" if pnl_amount >= 0 else "text-rose-600"
        pnl_sign = "+" if pnl_amount >= 0 else ""
        
        action_advice = ""
        if tech_strat:
            summary_strat = tech_strat.get("summary", {})
            entry_range = summary_strat.get("entry_range")
            stop_loss_range = summary_strat.get("stop_loss_range")
            target_range = summary_strat.get("target_range")
            
            entry_range_str = format_price_range(entry_range)
            stop_loss_range_str = format_price_range(stop_loss_range)
            target_range_str = format_price_range(target_range)
            
            sl_min = stop_loss_range[0] if isinstance(stop_loss_range, (list, tuple)) and len(stop_loss_range) > 0 else 0.0
            
            if pnl_amount >= 0:
                if user_stop_loss is not None and user_stop_loss < sl_min:
                    action_advice = f"目前持仓处于<strong>浮盈状态 ({pnl_sign}{pnl_percent:.2f}%)</strong>。股价目前为 {close_price:.2f} 元。由于量化策略引擎计算出的最新止损防线已上移至 <strong>{stop_loss_range_str}</strong>，强烈建议您在账户底层将止损位由原来的 <strong>{user_stop_loss:.2f} 元</strong>上调至 <strong>{sl_min:.2f} 元</strong>附近，通过保本上止损锁定浮盈。如果后市反弹至第一目标价区间 <strong>{target_range_str}</strong>，建议分批分档止盈减持。"
                else:
                    action_advice = f"目前持仓处于<strong>浮盈状态 ({pnl_sign}{pnl_percent:.2f}%)</strong>。股价目前为 {close_price:.2f} 元。股价已处于量化建议建仓区间（{entry_range_str}）上方，建议持有待涨。密切关注量化策略设定的止损防线 <strong>{stop_loss_range_str}</strong>，一旦跌破建议果断离场锁定利润；反弹至第一目标止盈区间 <strong>{target_range_str}</strong> 可分批止盈。"
            else:
                action_advice = f"目前持仓处于<strong>浮亏状态 ({pnl_percent:.2f}%)</strong>。股价目前为 {close_price:.2f} 元。当前股价已运行至量化防守下限附近，量化设定的安全止损防线为 <strong>{stop_loss_range_str}</strong>。请密切关注日线级收盘是否跌破该量化防线。若跌破，应考虑坚决执行防守性降仓，防范下行风险扩大；若在此企稳反弹，可待价格回升至成本线或目标止盈区间 <strong>{target_range_str}</strong> 时逢高减仓。"
        else:
            action_advice = f"目前持仓处于{'浮盈' if pnl_amount >= 0 else '浮亏'}状态。股价目前为 {close_price:.2f} 元。未检测到特定量化趋势指标。请继续关注个股长期基本面成长质量，设置合理止损位（当前个人设定为 {f'{user_stop_loss:.2f} 元' if user_stop_loss else '未设定'}）进行中长线防御性持股。"

        portfolio_advice_html = f"""
        <div class="bg-slate-50 border border-slate-200 p-6 rounded-2xl mb-8 shadow-sm">
            <div class="flex items-center justify-between mb-6">
                <h3 class="text-2xl font-black text-slate-800 flex items-center">
                    <span class="mr-3">👤</span> 我的持仓实战会诊与对账
                </h3>
                <span class="bg-blue-100 text-blue-800 text-xs font-black px-3 py-1.5 rounded-full">对账版本: v1.3.0</span>
            </div>
            
            <div class="grid md:grid-cols-4 gap-6 mb-6">
                <!-- 持仓股数 -->
                <div class="bg-white p-5 rounded-xl border border-slate-100 shadow-sm">
                    <p class="text-slate-400 text-xs font-bold mb-1">当前持仓数量</p>
                    <p class="text-3xl font-black text-slate-800">{shares} 股</p>
                </div>
                <!-- 成本价格 -->
                <div class="bg-white p-5 rounded-xl border border-slate-100 shadow-sm">
                    <p class="text-slate-400 text-xs font-bold mb-1">持仓均价 / 成本</p>
                    <p class="text-3xl font-black text-slate-800">{cost:.3f} 元</p>
                </div>
                <!-- 当前盈亏额 -->
                <div class="bg-white p-5 rounded-xl border border-slate-100 shadow-sm">
                    <p class="text-slate-400 text-xs font-bold mb-1">浮动盈亏额</p>
                    <p class="text-3xl font-black {pnl_color}">{pnl_sign}{pnl_amount:.2f} 元</p>
                </div>
                <!-- 当前盈亏率 -->
                <div class="bg-white p-5 rounded-xl border border-slate-100 shadow-sm">
                    <p class="text-slate-400 text-xs font-bold mb-1">浮动盈亏率</p>
                    <p class="text-3xl font-black {pnl_color}">{pnl_sign}{pnl_percent:.2f}%</p>
                </div>
            </div>
            
            <!-- 对账及行动指令 -->
            <div class="bg-blue-50/50 p-6 rounded-2xl border border-blue-100">
                <h4 class="text-lg font-black text-blue-900 mb-2 flex items-center">
                    <span class="mr-2">⚡</span> 实战对账优化行动指令
                </h4>
                <p class="text-blue-800 leading-relaxed text-sm">
                    {action_advice}
                </p>
            </div>
        </div>
        """
    else:
        entry_range_str = "N/A"
        stop_loss_range_str = "N/A"
        if tech_strat:
            summary_strat = tech_strat.get("summary", {})
            entry_range_str = format_price_range(summary_strat.get("entry_range"))
            stop_loss_range_str = format_price_range(summary_strat.get("stop_loss_range"))
            
        portfolio_advice_html = f"""
        <div class="bg-slate-50 border border-slate-200 p-6 rounded-2xl mb-8 shadow-sm">
            <div class="flex items-center justify-between mb-4">
                <h3 class="text-2xl font-black text-slate-800 flex items-center">
                    <span class="mr-3">👤</span> 我的持仓实战会诊
                </h3>
                <span class="bg-slate-100 text-slate-600 text-xs font-bold px-3 py-1 rounded-full">当前未持仓</span>
            </div>
            <p class="text-slate-600 text-sm mb-4">您目前尚未持有该股票。以下是基于量化策略引擎提供的首笔建仓行动建言：</p>
            <div class="bg-slate-100 p-5 rounded-xl border border-slate-200 text-slate-700 text-sm leading-relaxed">
                👉 <strong>建仓建议</strong>：当前收盘价为 <strong>{close_price:.2f} 元</strong>。量化策略引擎建议的首笔最佳建仓区间为 <strong>{entry_range_str}</strong>。若您看好该股长线成长模式，可等待股价回调回踩至建议建仓区间内时分批建仓，短期策略建议设立止损区间为 <strong>{stop_loss_range_str}</strong>。
            </div>
        </div>
        """

    # 6. 催化剂去水舆情看板生成
    catalyst_analysis = analysis_data.get("catalyst_analysis", {})
    news_items_html = ""
    if catalyst_analysis:
        try:
            from invest_core.catalyst_widget import build_catalyst_html_widget
            news_items_html = build_catalyst_html_widget(catalyst_analysis)
        except Exception as e:
            logger.warning(f"导入/运行 catalyst_widget 失败: {e}")
            news_items_html = safe_html_fragment(
                analysis_data.get('news_items'),
                '<div class="news-item"><p>暂无资讯</p></div>'
            )
    else:
        news_items_html = safe_html_fragment(
            analysis_data.get('news_items'),
            '<div class="news-item"><p>暂无资讯</p></div>'
        )

    placeholders = {
        '__REPORT_SYMBOL__': safe_html_escape(config.get('symbol', 'N/A')),
        '__REPORT_NAME__': safe_html_escape(config.get('name', 'N/A')),
        '__REPORT_UPDATE_TIME__': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        '__REPORT_BUSINESS_MODEL__': safe_html_escape(analysis_data.get('business_model', '暂无数据')),
        '__REPORT_COMPETITIVE_ADVANTAGE__': safe_html_escape(analysis_data.get('competitive_advantage', '暂无数据')),
        '__REPORT_PE_TTM__': safe_html_escape(pe_val),
        '__REPORT_PB_RATIO__': safe_html_escape(pb_val),
        '__REPORT_ROE_5Y__': safe_html_escape(roe_val),
        '__REPORT_SCORE_BADGE__': safe_html_escape(score_badge_str),
        '__CNINFO_WARNING_WIDGET__': cninfo_warning_html,
        '__RADAR_SCORES_JSON__': radar_scores_json,
        '__PORTFOLIO_ADVICE_WIDGET__': portfolio_advice_html,
        '__REPORT_FINANCIAL_ANALYSIS__': safe_html_escape(analysis_data.get('financial_analysis', '暂无分析')),
        '__REPORT_TECHNICAL_ANALYSIS__': safe_html_escape(analysis_data.get('technical_analysis', '暂无分析')),
        '__REPORT_TREND_ANALYSIS__': safe_html_escape(analysis_data.get('trend_analysis', '暂无分析')),
        '__REPORT_NEWS_ITEMS__': news_items_html,
        '__REPORT_RISKS__': safe_html_fragment(
            analysis_data.get('risks'),
            '<li>暂无风险提示</li>'
        ),
        '__TECHNICAL_STRATEGY_DECISION_WIDGET__': technical_strategy_widget_html,
        '__REPORT_RECOMMENDATION__': safe_html_escape(recommendation_val),
        '__REPORT_ENTRY_PRICE__': safe_html_escape(entry_price_val),
        '__REPORT_TARGET_PRICE__': safe_html_escape(target_price_val),
        '__REPORT_STOP_LOSS__': safe_html_escape(stop_loss_val),
        '__REPORT_SUMMARY_LOGIC__': safe_html_escape(analysis_data.get('summary_logic', '暂无总结')),
        '__KLINE_DATA_JSON__': safe_json_escape(kline_data)
    }

    final_html = html_template
    for key, value in placeholders.items():
        final_html = final_html.replace(key, value)

    output_path = resolve_path(config.get('output_path', 'report.html'), base_dir)
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(final_html)
    except Exception as e:
        logger.error(f"写入报告文件失败: {e}")
        return None

    logger.info(f"报告生成成功: {output_path}")
    payload = build_report_payload(
        config,
        output_path=output_path,
        template_path=template_path,
        kline_path=kline_path,
        kline_data=kline_data,
        analysis_data=analysis_data,
        validation_errors=validation_errors,
    )
    return {
        "html_path": output_path,
        "json": payload,
    }


def generate_report_html(config: Dict[str, Any], config_dir: Optional[str] = None) -> bool:
    """
    生成报告 HTML

    Args:
        config: 配置字典，包含:
            - kline_json_path: K线数据文件路径
            - template_path: HTML 模板路径
            - output_path: 输出文件路径
            - symbol: 股票代码
            - name: 股票名称
            - analysis_data: 分析数据字典

    Returns:
        是否生成成功
    """
    return generate_report_bundle(config, config_dir=config_dir) is not None


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description='生成股票深度投研报告')
    parser.add_argument('config', help='配置文件路径 (JSON 格式)')
    parser.add_argument('--output', '-o', help='输出文件路径 (覆盖配置文件)')
    parser.add_argument('--verbose', '-v', action='store_true', help='详细输出')
    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument('--json-only', action='store_true', help='只输出标准 JSON 元数据')
    output_group.add_argument('--html-only', action='store_true', help='只输出 HTML 报告结果，不输出 JSON')
    args = parser.parse_args(argv)

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    config_path = os.path.abspath(args.config)
    config_dir = os.path.dirname(config_path)

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
    except Exception as e:
        print(f"错误: 无法加载配置文件: {e}", file=sys.stderr)
        return 1

    if args.output:
        config['output_path'] = os.path.abspath(args.output)

    required = ['symbol', 'name', 'analysis_data']
    missing = [k for k in required if k not in config]
    if missing:
        print(f"错误: 配置缺少必需字段: {missing}", file=sys.stderr)
        return 1

    bundle = generate_report_bundle(config, config_dir=config_dir)
    if bundle is None:
        print("❌ 报告生成失败", file=sys.stderr)
        return 1

    if args.json_only:
        render_json_channel(bundle["json"])
        return 0

    print(f"✅ 报告生成成功: {bundle['html_path']}")
    if not args.html_only:
        render_json_channel(bundle["json"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
