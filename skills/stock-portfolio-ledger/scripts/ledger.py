import argparse
import json
import os
import sys

def check_dependencies():
    """运行前防御性依赖检查"""
    missing = []
    try:
        import requests
    except ImportError:
        missing.append("requests")
    try:
        # 兼容旧版本Python的zoneinfo垫片
        import zoneinfo
    except ImportError:
        try:
            import backports.zoneinfo
        except ImportError:
            missing.append("zoneinfo (Python 3.9+ 标配，或安装 backports.zoneinfo)")
    
    if missing:
        print(f"❌ 运行失败，缺少必要依赖: {', '.join(missing)}")
        print("提示: 请激活项目虚拟环境 `source .venv/bin/activate` 或运行 `uv sync --extra all` 同步环境。")
        sys.exit(1)

# 第一步先执行依赖检查，保障后续import不崩溃
check_dependencies()

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

# 添加 core 模块到路径
current_dir = os.path.dirname(os.path.abspath(__file__))

from invest_core.portfolio_ledger import (
    MARKET_ORDER,
    batch_get_quotes,
    build_comment,
    build_output_data,
    build_stock_entry,
    calculate_market_data,
    describe_snapshot,
    get_exchange_rates,
    load_portfolio,
    log,
    sync_portfolio_snapshot,
)
from invest_core.trading_calendar import query_trading_calendar


def get_beijing_time():
    return datetime.now(ZoneInfo("Asia/Shanghai"))


def get_market_dates(now, current_time, calendar):
    current_date = now.strftime("%Y-%m-%d")
    prev_dates = {
        "CN": calendar["markets"]["CN"]["prev_trading_day"],
        "HK": calendar["markets"]["HK"]["prev_trading_day"],
        "US": calendar["markets"]["US"]["prev_trading_day"],
    }
    cn_trading = calendar["markets"]["CN"]["is_trading_day"]
    hk_trading = calendar["markets"]["HK"]["is_trading_day"]
    us_trading = calendar["markets"]["US"]["is_trading_day"]

    if current_time < time(9, 30):
        market_dates = {
            "CN": prev_dates["CN"],
            "HK": prev_dates["HK"],
            "US": prev_dates["US"],
            "FUND": prev_dates["CN"],
        }
    elif current_time < time(21, 30):
        market_dates = {
            "CN": current_date if cn_trading else prev_dates["CN"],
            "HK": current_date if hk_trading else prev_dates["HK"],
            "US": prev_dates["US"],
            "FUND": prev_dates["CN"],
        }
    else:
        market_dates = {
            "CN": current_date if cn_trading else prev_dates["CN"],
            "HK": current_date if hk_trading else prev_dates["HK"],
            "US": current_date if us_trading else prev_dates["US"],
            "FUND": current_date if cn_trading else prev_dates["CN"],
        }

    return {code: value or current_date for code, value in market_dates.items()}


CALENDAR_MARKET_FOR = {"CN": "CN", "HK": "HK", "US": "US", "FUND": "CN"}


def _market_has_session(now, calendar, market_code):
    """该市场当次是否值得上报。

    满足其一即上报：① 报告日是该市场的交易日；② 该市场最近一个交易日就是昨天
    （盘前跑的时候，刚收盘的那一场正是要对账的对象）。
    两者都不满足 → 判定休市中：长假期间该市场连续多日没有新交易日，不能把长假前的
    旧行情当成「今日盈亏」重复上报（历史 bug：2026 国庆 10-01~10-07 每天重放 09-30 的 A股盈亏）。
    """
    cal_code = CALENDAR_MARKET_FOR.get(market_code, market_code)
    info = (calendar.get("markets") or {}).get(cal_code) or {}
    if info.get("is_trading_day"):
        return True
    yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    return info.get("prev_trading_day") == yesterday


def build_trading_period(now, calendar):
    current_time = now.time()
    cn_trading = calendar["markets"]["CN"]["is_trading_day"]
    hk_trading = calendar["markets"]["HK"]["is_trading_day"]
    us_trading = calendar["markets"]["US"]["is_trading_day"]
    market_dates = get_market_dates(now, current_time, calendar)

    if current_time < time(9, 30):
        show_markets = ["CN", "HK", "US", "FUND"]
        period = "pre_market"
        label = "盘前"
        us_status = "（隔夜）"
    elif current_time < time(21, 30):
        if cn_trading or hk_trading:
            show_markets = [m for m, on in [("CN", cn_trading), ("HK", hk_trading)] if on]
            period = "cn_market"
            label = "A股交易时段"
        else:
            show_markets = ["CN", "HK", "US", "FUND"]
            period = "non_trading"
            label = "非交易日"
        us_status = "（隔夜）"
    else:
        if cn_trading or hk_trading or us_trading:
            show_markets = []
            if cn_trading:
                show_markets.append("CN")
            if hk_trading:
                show_markets.append("HK")
            if us_trading:
                show_markets.append("US")
            if cn_trading:
                show_markets.append("FUND")
            
            period = "us_market"
            label = "美股交易时段"
            us_status = "（实时）" if us_trading else "（隔夜）"
        else:
            show_markets = ["CN", "HK", "US", "FUND"]
            period = "non_trading"
            label = "非交易日"
            us_status = "（隔夜）"

    # 休市守门：长假期间该市场连续无新交易日 → 整段不展示，避免重放长假前的旧行情
    show_markets = [m for m in show_markets if _market_has_session(now, calendar, m)]

    visible_dates = [market_dates[code] for code in show_markets if market_dates.get(code)]
    summary_date = max(visible_dates) if visible_dates else now.strftime("%Y-%m-%d")

    return {
        "period": period,
        "label": label,
        "date": summary_date,
        "market_dates": market_dates,
        "show_markets": show_markets,
        "us_status": us_status,
    }


def get_trading_period():
    now = get_beijing_time()
    cal = query_trading_calendar(now.strftime("%Y-%m-%d"))
    return build_trading_period(now, cal)


# 汇率取数统一在 core.portfolio_ledger.get_exchange_rates（多源实时 + 交叉校验 + 本地缓存）。
# 本文件不再保留副本：历史上这里和 core 各有一份实现，只改一处会造成
# 「测试通过但账单照旧」的假修复。要调整汇率来源，改 core。


def build_ledger_data(portfolio_path, force_markets=None, manual_usd=None, manual_hkd=None, sync=True):
    # 持仓的唯一真实来源是 gist，本地 portfolio.json 只是快照 —— 出账前先对齐，
    # 否则会拿陈旧快照出账（用 --no-sync 可显式跳过，离线调试时才用）。
    sync_portfolio_snapshot(skip=not sync, out_path=os.path.expanduser(str(portfolio_path)))
    exchange_rates = get_exchange_rates(manual_usd, manual_hkd)
    portfolio = load_portfolio(portfolio_path)
    describe_snapshot(portfolio)
    holdings = portfolio.get("holdings", [])
    period_info = get_trading_period()
    
    # 支持强行展示指定市场
    if force_markets is not None:
        log(f"ℹ️ 强行覆盖对账单市场展示为: {force_markets}")
        period_info["show_markets"] = force_markets
        period_info["label"] = f"{period_info['label']} (强行覆盖)"
        # 如果强行包含了US市场，设置其实时/隔夜状态标识
        if "US" in force_markets and period_info.get("us_status") == "（隔夜）":
            # 维持原样，或者判断如果当前真的在美股时间段则实时
            pass

    active_holdings = [holding for holding in holdings if holding["market"] in period_info["show_markets"]]
    all_quotes = batch_get_quotes(active_holdings)
    market_data = calculate_market_data(
        holdings,
        period_info["show_markets"],
        all_quotes,
        period_info.get("us_status", "（隔夜）"),
        exchange_rates,
    )
    return build_output_data(period_info, market_data, exchange_rates)


def _n(v, plus=False):
    """数值格式化：None → '—'"""
    if v is None:
        return "—"
    return f"+{round(v, 2)}" if (plus and v > 0) else str(round(v, 2))


def render_markdown(output_data):
    summary = output_data["summary"]
    lines = [f"## {summary['date']} 全市场总盈亏 {summary['total_pnl_cny']} 元 ({summary['period']})", ""]
    if summary.get("cum_pnl_cny") is not None:
        lines += [
            f"**累计总盈亏（实际成本法，含已实现）: {summary['cum_pnl_cny']} 元"
            f"｜其中历史已实现 {summary['realized_pnl_cny']} 元**",
            "",
        ]

    footnotes = []
    for m_code in MARKET_ORDER:
        market = output_data["markets"].get(m_code)
        if not market:
            continue
        header = f"## {market['name']}对账单 {market['status']}\n{market['name']}今日盈亏: {market['pnl']} {market['unit']}"
        if m_code in {"HK", "US"}:
            header += f"（{market['pnl_cny']} 人民币）"
        if market.get("cum_pnl") is not None:
            header += (f"\n{market['name']}累计总盈亏: {market['cum_pnl']} {market['unit']}"
                       f"（{market['cum_pnl_cny']} 人民币）")
            if market.get("realized_pnl"):
                header += f"，含历史已实现 {market['realized_pnl']} {market['unit']}"
        lines.append(header)
        lines.append("| 股票/基金名称 | 今日盈亏 | 今日涨跌幅 | 持仓盈亏率 | 累计总盈亏 | 简评 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
        for stock in market["holdings"]:
            cum_str = _n(stock.get("cum_pnl_amt"), plus=True)
            if stock.get("realized_pnl"):
                cum_str += " ※"
                note = stock.get("cost_basis") or "含历史已实现盈亏"
                footnotes.append(
                    f"- {stock['name']}（{m_code}）：已实现 {stock['realized_pnl']} {market['unit']}"
                    f"｜成本口径：{note}"
                )
            pct_str = f"+{round(stock['today_pct'], 2)}%" if stock["today_pct"] > 0 \
                else f"{round(stock['today_pct'], 2)}%"
            total_pct_str = "—" if stock.get("total_pct") is None else f"{round(stock['total_pct'], 2)}%"
            lines.append(
                f"| {stock['name']} | {_n(stock['today_pnl'], plus=True)} | {pct_str} | "
                f"{total_pct_str} | {cum_str} | {stock['comment']} |"
            )
        lines.extend(["", ""])

    if footnotes:
        lines.append("### ※ 已实现盈亏与成本口径说明")
        lines.extend(footnotes)
    return "\n".join(lines)


def process_ledger(portfolio_path, output_json=False, force_markets=None, manual_usd=None, manual_hkd=None, sync=True):
    output_data = build_ledger_data(portfolio_path, force_markets, manual_usd, manual_hkd, sync=sync)

    if output_json:
        print(json.dumps(output_data, ensure_ascii=False, indent=2))
        return

    print(render_markdown(output_data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OpenClaw 全市场持仓对账单工具")
    parser.add_argument("--portfolio", required=True, help="底仓 portfolio.json 的路径（绝对或相对于项目根目录）")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出结果")
    parser.add_argument("--force-market", type=str, default=None, 
                        help="强行展示的交易市场，逗号分隔，如: CN,HK,US,FUND")
    parser.add_argument("--usd-cny", type=float, default=None, help="手动指定美元兑人民币汇率")
    parser.add_argument("--hkd-cny", type=float, default=None, help="手动指定港币兑人民币汇率")
    parser.add_argument("--no-sync", action="store_true",
                        help="跳过出账前的 gist 持仓同步（默认每次运行都会先同步，"
                             "因为 gist 才是持仓的唯一真实来源，本地只是快照）")
    
    args = parser.parse_args()
    
    force_list = None
    if args.force_market:
        force_list = [m.strip().upper() for m in args.force_market.split(",")]
        
    process_ledger(
        args.portfolio, 
        args.json, 
        force_markets=force_list, 
        manual_usd=args.usd_cny, 
        manual_hkd=args.hkd_cny,
        sync=not args.no_sync,
    )
