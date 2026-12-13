from __future__ import annotations

import json
import os

import pandas as pd


HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="utf-8">
    <title>{symbol} K线分析图</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ background: #f5f5f5; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }}
        .container {{ max-width: 1400px; margin: 0 auto; padding: 20px; }}
        .header {{ background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
        .header h1 {{ font-size: 24px; color: #333; }}
        .header .info {{ color: #666; font-size: 14px; margin-top: 8px; }}
        #chart {{ width: 100%; height: 800px; background: white; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{title}</h1>
            <div class="info">数据来源: 腾讯财经 | 显示最近 {count} 个交易日</div>
        </div>
        <div id="chart"></div>
    </div>

    <script>
        const rawData = {kline_json};

        function calculateMA(period, data) {{
            const result = [];
            for (let i = 0; i < data.length; i++) {{
                if (i < period - 1) {{
                    result.push('-');
                    continue;
                }}
                let sum = 0;
                for (let j = 0; j < period; j++) {{
                    sum += data[i - j].Close;
                }}
                result.push((sum / period).toFixed(2));
            }}
            return result;
        }}

        function calculateBOLL(period, data) {{
            const result = {{ up: [], mb: [], dn: [] }};
            for (let i = 0; i < data.length; i++) {{
                if (i < period - 1) {{
                    result.up.push('-');
                    result.mb.push('-');
                    result.dn.push('-');
                    continue;
                }}
                let sum = 0;
                for (let j = 0; j < period; j++) {{
                    sum += data[i - j].Close;
                }}
                const ma = sum / period;
                let variance = 0;
                for (let j = 0; j < period; j++) {{
                    variance += Math.pow(data[i - j].Close - ma, 2);
                }}
                const std = Math.sqrt(variance / period);
                result.mb.push(ma.toFixed(2));
                result.up.push((ma + 2 * std).toFixed(2));
                result.dn.push((ma - 2 * std).toFixed(2));
            }}
            return result;
        }}

        function calculateMACD(data) {{
            const result = {{ macd: [], diff: [], dea: [] }};
            const fast = 12, slow = 26, signal = 9;

            let emaFast = data[0].Close, emaSlow = data[0].Close, emaDea = 0;

            for (let i = 0; i < data.length; i++) {{
                const close = data[i].Close;

                if (i === 0) {{
                    emaFast = close;
                    emaSlow = close;
                }} else {{
                    emaFast = close * (2 / (fast + 1)) + emaFast * (1 - 2 / (fast + 1));
                    emaSlow = close * (2 / (slow + 1)) + emaSlow * (1 - 2 / (slow + 1));
                }}

                const diff = emaFast - emaSlow;

                if (i < slow - 1) {{
                    result.diff.push(diff.toFixed(4));
                    result.dea.push('-');
                    result.macd.push('-');
                }} else {{
                    if (i === slow - 1) {{
                        emaDea = diff;
                    }} else {{
                        emaDea = diff * (2 / (signal + 1)) + emaDea * (1 - 2 / (signal + 1));
                    }}
                    const macd = (diff - emaDea) * 2;
                    result.diff.push(diff.toFixed(4));
                    result.dea.push(emaDea.toFixed(4));
                    result.macd.push(macd.toFixed(4));
                }}
            }}
            return result;
        }}

        const dates = rawData.map(item => item.Date);
        const values = rawData.map(item => [item.Open, item.Close, item.Low, item.High]);
        const volumes = rawData.map((item, i) => [i, item.Volume, item.Open > item.Close ? 1 : -1]);

        const ma5 = calculateMA(5, rawData);
        const ma30 = calculateMA(30, rawData);
        const boll = calculateBOLL(20, rawData);
        const macd = calculateMACD(rawData);

        const chart = echarts.init(document.getElementById('chart'));

        const option = {{
            backgroundColor: '#fff',
            tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'cross' }} }},
            legend: {{ data: ['K线', 'MA5', 'MA30', 'MA60', 'MA200', '布林上轨', '布林中轨', '布林下轨', '成交量', 'MACD', 'DIF', 'DEA'], top: 10 }},
            grid: [
                {{ left: '8%', right: '5%', height: '50%', top: '8%' }},
                {{ left: '8%', right: '5%', top: '65%', height: '12%' }},
                {{ left: '8%', right: '5%', top: '82%', height: '12%' }}
            ],
            xAxis: [
                {{ type: 'category', data: dates, boundaryGap: false, axisLine: {{ onZero: false }} }},
                {{ type: 'category', gridIndex: 1, data: dates, boundaryGap: false, axisLabel: {{ show: false }} }},
                {{ type: 'category', gridIndex: 2, data: dates, boundaryGap: false, axisLabel: {{ show: false }} }}
            ],
            yAxis: [
                {{ scale: true, splitLine: {{ show: true, lineStyle: {{ color: '#eee' }} }} }},
                {{ gridIndex: 1, splitNumber: 2, splitLine: {{ show: false }} }},
                {{ gridIndex: 2, splitNumber: 2, splitLine: {{ show: false }} }}
            ],
            dataZoom: [{{ type: 'inside', xAxisIndex: [0, 1, 2], start: 70, end: 100 }}, {{ show: true, xAxisIndex: [0, 1, 2], type: 'slider', bottom: 5, start: 70, end: 100 }}],
            series: [
                {{ name: 'K线', type: 'candlestick', data: values, itemStyle: {{ color: '#ef5350', color0: '#26a69a' }} }},
                {{ name: 'MA5', type: 'line', data: ma5, smooth: true, symbol: 'none', lineStyle: {{ width: 1, color: '#e91e63' }} }},
                {{ name: 'MA30', type: 'line', data: ma30, smooth: true, symbol: 'none', lineStyle: {{ width: 1, color: '#2196f3' }} }},
                {{ name: 'MA60', type: 'line', data: calculateMA(60, rawData), smooth: true, symbol: 'none', lineStyle: {{ width: 1, color: '#9c27b0' }} }},
                {{ name: 'MA200', type: 'line', data: calculateMA(200, rawData), smooth: true, symbol: 'none', lineStyle: {{ width: 1, color: '#ff9800' }} }},
                {{ name: '布林上轨', type: 'line', data: boll.up, smooth: true, lineStyle: {{ width: 1, color: 'rgba(33,150,243,0.5)', type: 'dashed' }}, symbol: 'none' }},
                {{ name: '布林中轨', type: 'line', data: boll.mb, smooth: true, lineStyle: {{ width: 1, color: 'rgba(156,39,176,0.7)' }}, symbol: 'none' }},
                {{ name: '布林下轨', type: 'line', data: boll.dn, smooth: true, lineStyle: {{ width: 1, color: 'rgba(33,150,243,0.5)', type: 'dashed' }}, symbol: 'none' }},
                {{ name: 'Vol', type: 'bar', xAxisIndex: 1, yAxisIndex: 1, data: volumes, itemStyle: {{ color: function(p) {{ return p.data[2] > 0 ? '#26a69a' : '#ef5350'; }} }} }},
                {{ name: 'MACD', type: 'bar', xAxisIndex: 2, yAxisIndex: 2, data: macd.macd, itemStyle: {{ color: function(p) {{ return p.data >= 0 ? '#ef5350' : '#26a69a'; }} }} }},
                {{ name: 'DIF', type: 'line', xAxisIndex: 2, yAxisIndex: 2, data: macd.diff, smooth: true, symbol: 'none', lineStyle: {{ width: 1, color: '#2196f3' }} }},
                {{ name: 'DEA', type: 'line', xAxisIndex: 2, yAxisIndex: 2, data: macd.dea, smooth: true, symbol: 'none', lineStyle: {{ width: 1, color: '#ff9800' }} }}
            ]
        }};

        chart.setOption(option);
        window.onresize = chart.resize;
    </script>
</body>
</html>'''


def generate_kline_chart_html(symbol, period, df: pd.DataFrame):
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise ValueError("K线数据无效或为空")

    kline_json = json.dumps(df.to_dict(orient="records"), ensure_ascii=False)
    title = f"{symbol} {period.upper()} 线技术分析图"
    return HTML_TEMPLATE.format(
        symbol=symbol,
        title=title,
        count=len(df),
        kline_json=kline_json,
    )


def write_kline_chart_html(symbol, period, df: pd.DataFrame, output_file="kline.html"):
    html_content = generate_kline_chart_html(symbol, period, df)
    output_path = os.path.abspath(output_file)
    if not output_path.endswith(".html"):
        output_path += ".html"

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    return output_path
