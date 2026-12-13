#!/usr/bin/env python3
import json
import os
import sys

def generate_report_html(symbol, name, analysis_data, kline_json_path, output_path):
    # 1. 加载 K 线原始数据
    try:
        with open(kline_json_path, 'r') as f:
            kline_data = f.read()
    except Exception as e:
        print(f"Error loading K-line data: {e}")
        return False

    # 2. 构建 HTML 模板 (内联样式和 JS 逻辑)
    # 使用 Tailwind CDN 和 ECharts CDN
    html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="utf-8">
    <title>{symbol} {name} 深度投研报告 - Redhood</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{ background-color: #f8fafc; color: #1e293b; }}
        .card {{ background: white; border-radius: 12px; box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1); padding: 2rem; margin-bottom: 2rem; }}
        h1, h2, h3 {{ color: #0f172a; font-weight: 700; }}
        .bullish {{ color: #ef4444; }}
        .bearish {{ color: #22c55e; }}
        .tag {{ display: inline-block; padding: 0.25rem 0.75rem; border-radius: 9999px; font-size: 0.875rem; background: #e2e8f0; margin-right: 0.5rem; }}
    </style>
</head>
<body class="p-4 md:p-8">
    <div class="max-w-6xl mx-auto">
        <!-- Header -->
        <header class="mb-10 text-center">
            <h1 class="text-4xl mb-2">{name} ({symbol}) 机构级投研分析报告</h1>
            <p class="text-slate-500">数据截至: {update_time} | 报告等级: 深度专业</p>
        </header>

        <!-- 1. 公司概况 -->
        <section class="card">
            <h2 class="text-2xl border-b pb-3 mb-6 flex items-center">
                <span class="mr-2">🏢</span> 1. 公司概况与商业模式
            </h2>
            <div class="grid md:grid-cols-2 gap-8">
                <div>
                    <h3 class="text-lg mb-2">【核心业务】</h3>
                    <p class="text-slate-600 leading-relaxed">{business_model}</p>
                </div>
                <div>
                    <h3 class="text-lg mb-2">【竞争优势】</h3>
                    <p class="text-slate-600 leading-relaxed">{competitive_advantage}</p>
                </div>
            </div>
        </section>

        <!-- 2. 基本面深度分析 -->
        <section class="card">
            <h2 class="text-2xl border-b pb-3 mb-6 flex items-center">
                <span class="mr-2">📊</span> 2. 基本面深度分析
            </h2>
            <div class="grid md:grid-cols-3 gap-4 mb-8">
                <div class="bg-slate-50 p-4 rounded-lg">
                    <p class="text-sm text-slate-500">市盈率 (PE TTM)</p>
                    <p class="text-2xl font-bold">{pe_ttm}</p>
                </div>
                <div class="bg-slate-50 p-4 rounded-lg">
                    <p class="text-sm text-slate-500">市净率 (PB)</p>
                    <p class="text-2xl font-bold">{pb_ratio}</p>
                </div>
                <div class="bg-slate-50 p-4 rounded-lg">
                    <p class="text-sm text-slate-500">ROE (5年均值)</p>
                    <p class="text-2xl font-bold">{roe_5y}</p>
                </div>
            </div>
            <h3 class="text-lg mb-4">【财务健康度 & 业绩预测】</h3>
            <p class="text-slate-600 mb-4">{financial_analysis}</p>
        </section>

        <!-- 3. 可视化图表 -->
        <section class="card">
            <h2 class="text-2xl border-b pb-3 mb-6 flex items-center">
                <span class="mr-2">📈</span> 3. K线图可视化 (三窗联动)
            </h2>
            <div id="kline-chart" style="height: 700px; width: 100%;"></div>
        </section>

        <!-- 4. 技术面与趋势分析 -->
        <section class="card">
            <h2 class="text-2xl border-b pb-3 mb-6 flex items-center">
                <span class="mr-2">🧭</span> 4. 技术面深度分析
            </h2>
            <div class="bg-slate-50 p-6 rounded-lg mb-4">
                <p class="leading-relaxed">{technical_analysis}</p>
            </div>
        </section>

        <!-- 5. 消息面与舆情分析 -->
        <section class="card">
            <h2 class="text-2xl border-b pb-3 mb-6 flex items-center">
                <span class="mr-2">📡</span> 5. 消息面与舆情分析
            </h2>
            <div class="space-y-4">
                {news_items}
            </div>
        </section>

        <!-- 6. 风险因素 -->
        <section class="card">
            <h2 class="text-2xl border-b pb-3 mb-6 flex items-center">
                <span class="mr-2">⚠️</span> 6. 风险因素与敏感性分析
            </h2>
            <ul class="list-disc list-inside text-slate-600 space-y-2">
                {risks}
            </ul>
        </section>

        <!-- 7. 投资建议 -->
        <section class="card bg-slate-900 text-white">
            <h2 class="text-2xl border-b border-slate-700 pb-3 mb-6 flex items-center text-white">
                <span class="mr-2">💡</span> 7. 投资建议与结论
            </h2>
            <div class="grid md:grid-cols-2 gap-8">
                <div>
                    <div class="mb-4">
                        <span class="text-slate-400 text-sm uppercase tracking-wider">评级建议:</span>
                        <p class="text-3xl font-bold text-yellow-400">{recommendation}</p>
                    </div>
                    <div class="mb-4">
                        <span class="text-slate-400 text-sm uppercase tracking-wider">目标价区间:</span>
                        <p class="text-2xl font-bold">{target_price}</p>
                    </div>
                </div>
                <div class="border-l border-slate-700 pl-8">
                    <p class="text-xl italic font-serif leading-relaxed">"{summary_logic}"</p>
                </div>
            </div>
        </section>

        <footer class="mt-12 text-center text-slate-400 text-sm pb-10">
            <p>本报告由 Redhood AI 投研大脑自动生成 | 数据来源：腾讯财经、SearxNG、自有研报库</p>
            <p class="mt-2">股市有风险，投资需谨慎。</p>
        </footer>
    </div>

    <script>
        const rawData = {kline_data};
        
        function calculateMA(dayCount, data) {{
            var result = [];
            for (var i = 0, len = data.length; i < len; i++) {{
                if (i < dayCount) {{ result.push('-'); continue; }}
                var sum = 0;
                for (var j = 0; j < dayCount; j++) {{ sum += data[i - j].Close; }}
                result.push((sum / dayCount).toFixed(2));
            }}
            return result;
        }}

        function calculateMACD(data) {{
            let ema12 = [], ema26 = [], diff = [], dea = [], macd = [];
            let k12 = 2/13, k26 = 2/27, k9 = 2/10;
            data.forEach((item, i) => {{
                let close = item.Close;
                if(i==0){{
                    ema12[i] = ema26[i] = close;
                    dea[i] = 0;
                }} else {{
                    ema12[i] = close * k12 + ema12[i-1] * (1-k12);
                    ema26[i] = close * k26 + ema26[i-1] * (1-k26);
                }}
                diff[i] = (ema12[i] - ema26[i]).toFixed(3);
                if(i>0) dea[i] = (diff[i] * k9 + dea[i-1] * (1-k9));
                else dea[i] = 0;
                macd[i] = (2 * (diff[i] - dea[i])).toFixed(3);
            }});
            return {{ diff, dea: dea.map(v => v.toFixed(3)), macd }};
        }}

        const dates = rawData.map(item => item.Date);
        const values = rawData.map(item => [item.Open, item.Close, item.Low, item.High]);
        const volumes = rawData.map((item, i) => [i, item.Volume, item.Open > item.Close ? 1 : -1]);
        const macdData = calculateMACD(rawData);

        const chart = echarts.init(document.getElementById('kline-chart'));
        const option = {{
            tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'cross' }} }},
            legend: {{ data: ['K线', 'MA5', 'MA30', 'MA60', 'MA120'], top: 0 }},
            grid: [
                {{ left: '5%', right: '5%', height: '50%' }},
                {{ left: '5%', right: '5%', top: '65%', height: '12%' }},
                {{ left: '5%', right: '5%', top: '80%', height: '12%' }}
            ],
            xAxis: [
                {{ type: 'category', data: dates, boundaryGap: false, axisLine: {{ onZero: false }} }},
                {{ type: 'category', gridIndex: 1, data: dates, boundaryGap: false, axisLabel: {{ show: false }} }},
                {{ type: 'category', gridIndex: 2, data: dates, boundaryGap: false, axisLabel: {{ show: false }} }}
            ],
            yAxis: [
                {{ scale: true, splitArea: {{ show: true }} }},
                {{ gridIndex: 1, splitNumber: 3, axisLabel: {{ show: false }}, axisLine: {{ show: false }}, axisTick: {{ show: false }}, splitLine: {{ show: false }} }},
                {{ gridIndex: 2, splitNumber: 3, axisLabel: {{ show: false }}, axisLine: {{ show: false }}, axisTick: {{ show: false }}, splitLine: {{ show: false }} }}
            ],
            dataZoom: [{{ type: 'inside', xAxisIndex: [0, 1, 2], start: 85, end: 100 }}, {{ show: true, xAxisIndex: [0, 1, 2], type: 'slider', top: '94%', start: 85, end: 100 }}],
            series: [
                {{ name: 'K线', type: 'candlestick', data: values, itemStyle: {{ color: '#ef4444', color0: '#22c55e', borderColor: '#ef4444', borderColor0: '#22c55e' }} }},
                {{ name: 'MA5', type: 'line', data: calculateMA(5, rawData), smooth: true, lineStyle: {{ opacity: 0.5 }} }},
                {{ name: 'MA30', type: 'line', data: calculateMA(30, rawData), smooth: true, lineStyle: {{ opacity: 0.5 }} }},
                {{ name: 'MA60', type: 'line', data: calculateMA(60, rawData), smooth: true, lineStyle: {{ opacity: 0.5 }} }},
                {{ name: 'MA120', type: 'line', data: calculateMA(120, rawData), smooth: true, lineStyle: {{ opacity: 0.5 }} }},
                {{ name: 'Vol', type: 'bar', xAxisIndex: 1, yAxisIndex: 1, data: volumes, itemStyle: {{ color: function(p){{ return p.data[2] > 0 ? '#22c55e' : '#ef4444'; }} }} }},
                {{ name: 'MACD', type: 'bar', xAxisIndex: 2, yAxisIndex: 2, data: macdData.macd, itemStyle: {{ color: function(p){{ return p.data >= 0 ? '#ef4444' : '#22c55e'; }} }} }},
                {{ name: 'DIFF', type: 'line', xAxisIndex: 2, yAxisIndex: 2, data: macdData.diff, lineStyle: {{ color: '#2196F3', width: 1 }} }},
                {{ name: 'DEA', type: 'line', xAxisIndex: 2, yAxisIndex: 2, data: macdData.dea, lineStyle: {{ color: '#FF9800', width: 1 }} }}
            ]
        }};
        chart.setOption(option);
    </script>
</body>
</html>
"""
    # 填充分析数据
    final_html = html_template.format(
        symbol=symbol,
        name=name,
        update_time=analysis_data.get('update_time', 'N/A'),
        business_model=analysis_data.get('business_model', 'N/A'),
        competitive_advantage=analysis_data.get('competitive_advantage', 'N/A'),
        pe_ttm=analysis_data.get('pe_ttm', 'N/A'),
        pb_ratio=analysis_data.get('pb_ratio', 'N/A'),
        roe_5y=analysis_data.get('roe_5y', 'N/A'),
        financial_analysis=analysis_data.get('financial_analysis', 'N/A'),
        technical_analysis=analysis_data.get('technical_analysis', 'N/A'),
        news_items=analysis_data.get('news_items', 'N/A'),
        risks=analysis_data.get('risks', 'N/A'),
        recommendation=analysis_data.get('recommendation', '持有'),
        target_price=analysis_data.get('target_price', 'N/A'),
        summary_logic=analysis_data.get('summary_logic', 'N/A'),
        kline_data=kline_data
    )

    with open(output_path, 'w') as f:
        f.write(final_html)
    return True

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python generate_report.py config.json")
        sys.exit(1)
        
    config_path = sys.argv[1]
    with open(config_path, 'r') as f:
        config = json.load(f)
        
    success = generate_report_html(
        config['symbol'],
        config['name'],
        config['analysis_data'],
        config['kline_json_path'],
        config['output_path']
    )
    if success:
        print(f"Report generated successfully at {config['output_path']}")
    else:
        sys.exit(1)
