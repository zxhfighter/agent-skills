"""催化剂去水舆情看板 HTML 渲染组件（供 stock-catalyst-analyzer 与 stock-deep-dive-report 共享）。"""

from __future__ import annotations

from typing import Any, Dict


def build_catalyst_html_widget(catalyst_data: Dict[str, Any]) -> str:
    """生成重大去水催化剂拼图 HTML 看板。"""
    summary = catalyst_data.get("summary", {})
    catalysts = catalyst_data.get("catalysts", [])

    bias_map = {
        "Positive": '<span class="bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 px-2.5 py-1 rounded-md text-xs font-black">偏向乐观 (BULLISH)</span>',
        "Negative": '<span class="bg-rose-500/20 text-rose-300 border border-rose-500/30 px-2.5 py-1 rounded-md text-xs font-black">偏向避险 (BEARISH)</span>',
        "Neutral": '<span class="bg-slate-700 text-slate-300 border border-slate-600 px-2.5 py-1 rounded-md text-xs font-black">中性观望 (NEUTRAL)</span>',
    }
    bias_badge = bias_map.get(summary.get("sentiment_bias", "Neutral"), bias_map["Neutral"])

    cards_html = ""
    if not catalysts:
        cards_html = """
        <div class="p-4 bg-slate-100 rounded-xl border border-slate-200 text-center text-slate-500 text-xs">
            🔍 最近 30 天内未捕获到引发估值突变的重大特异性新闻或催化异动事件。
        </div>
        """
    else:
        category_map = {
            "M&A": "资产重组",
            "Capital": "资本动作",
            "Tech": "技术/核心突破",
            "Earnings": "业绩异动",
            "Conferences": "行业催化",
            "Regu": "监管合规风险",
        }

        for idx, item in enumerate(catalysts):
            category = item.get("category", "Tech")
            category_cn = category_map.get(category, category)

            impact = item.get("impact_level", "Neutral")
            timeline = item.get("timeline", "Short-Term")
            publish_time = item.get("publish_time", "")
            title = item.get("title", "未命名重大事件")
            dewatered_fact = item.get("dewatered_fact", "无去水干货提取")

            if "Positive" in impact:
                impact_class = "bg-emerald-500/10 text-emerald-600 border-emerald-200"
                impact_text = "多头催化"
            elif "Negative" in impact:
                impact_class = "bg-rose-500/10 text-rose-600 border-rose-200"
                impact_text = "空头风险"
            else:
                impact_class = "bg-slate-100 text-slate-600 border-slate-200"
                impact_text = "中性事件"

            timeline_map = {"Short-Term": "短线(1-5日)", "Medium-Term": "中线(数周)", "Long-Term": "长线(趋势)"}
            timeline_text = timeline_map.get(timeline, timeline)

            publish_badge = (
                f'<span class="bg-amber-50 text-amber-700 text-xs font-bold px-2 py-0.5 rounded-md border border-amber-100">{publish_time}</span>'
                if publish_time
                else ""
            )

            cards_html += f"""
            <div class="p-5 bg-white border border-slate-100 rounded-2xl mb-4 shadow-sm relative overflow-hidden transition hover:shadow-md">
                <div class="flex items-center justify-between mb-3">
                    <div class="flex items-center space-x-2">
                        <span class="bg-blue-50 text-blue-700 text-xs font-black px-2 py-0.5 rounded-md border border-blue-100">{category_cn}</span>
                        <span class="bg-slate-50 text-slate-600 text-xs font-bold px-2 py-0.5 rounded-md border border-slate-150">{timeline_text}</span>
                        <span class="{impact_class} text-xs font-black px-2 py-0.5 rounded-md border">{impact_text}</span>
                        {publish_badge}
                    </div>
                    <span class="text-slate-400 font-mono text-xs">EVENT #{idx+1:02d}</span>
                </div>
                <h4 class="font-bold text-slate-800 text-base mb-2">{title}</h4>
                <div class="bg-slate-50/50 p-4 rounded-xl border border-slate-100">
                    <p class="text-slate-400 text-xs uppercase font-black mb-1.5 flex items-center">
                        <span class="text-blue-500 mr-1.5">💧</span> 催化剂去水诊断 Facts (无水干货)
                    </p>
                    <p class="text-slate-700 text-sm leading-relaxed">{dewatered_fact}</p>
                </div>
            </div>
            """

    widget_html = f"""
    <div class="w-full">
        <!-- 头部对账元数据 -->
        <div class="bg-slate-50 border border-slate-100 p-4 rounded-xl mb-6 flex items-center justify-between shadow-sm">
            <div class="flex items-center space-x-3">
                <span class="text-2xl">🧩</span>
                <div>
                    <p class="text-slate-800 font-black text-lg">重大催化异动拼图与去水审计</p>
                    <p class="text-slate-500 text-xs">实时监控巨潮资讯、东方财富及全网舆情，通过 LLM 强行脱水脱油</p>
                </div>
            </div>
            {bias_badge}
        </div>
        
        <!-- 催化剂卡片列表 -->
        <div class="space-y-4">
            {cards_html}
        </div>
    </div>
    """
    return widget_html
