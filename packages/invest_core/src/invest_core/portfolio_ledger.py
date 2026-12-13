import json
import os
import subprocess
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from invest_core.data_fetcher.tencent_fund import TencentFundClient
from invest_core.data_fetcher.tencent_quote import TencentQuoteClient
from invest_core.data_utils.metrics import calc_today_pct, calc_total_pct
from invest_core.trading_calendar import query_trading_calendar

MARKET_ORDER = ["CN", "HK", "US", "FUND"]


def load_portfolio(path):
    with open(os.path.expanduser(path), "r", encoding="utf-8") as f:
        return json.load(f)


def normalize_holding(holding, index):
    if not isinstance(holding, dict):
        raise ValueError(f"第 {index} 条持仓不是对象")

    symbol = holding.get("证券代码") or holding.get("symbol")
    cost = holding["成本价"] if "成本价" in holding else holding.get("cost")
    shares = holding["持仓数量"] if "持仓数量" in holding else holding.get("shares")
    market = (holding.get("market") or "CN").upper()
    name = holding.get("证券名称") or holding.get("name") or symbol

    if not symbol:
        raise ValueError(f"第 {index} 条持仓缺少证券代码")
    if cost is None:
        raise ValueError(f"第 {index} 条持仓缺少成本价")
    if shares is None:
        raise ValueError(f"第 {index} 条持仓缺少持仓数量")
    if market not in MARKET_ORDER:
        raise ValueError(f"第 {index} 条持仓 market 非法: {market}")

    normalized = {
        "证券代码": str(symbol),
        "证券名称": str(name),
        "成本价": float(cost),
        "持仓数量": float(shares),
        "market": market,
    }
    # 实际成本法：透传可选字段（已实现盈亏 / 成本口径 / 备注 等），勿丢
    for extra in (
        "realized_pnl", "成本口径", "备注", "currency", "account",
        "nav_override", "fx_rate", "exclude_from_pnl", "类别",
    ):
        if extra in holding:
            normalized[extra] = holding[extra]
    return normalized


def normalize_portfolio(portfolio):
    if isinstance(portfolio, list):
        holdings = portfolio
    elif isinstance(portfolio, dict):
        holdings = portfolio.get("holdings", [])
    else:
        raise ValueError("持仓数据必须是 JSON 对象或数组")

    if not isinstance(holdings, list):
        raise ValueError("holdings 必须是数组")

    return [normalize_holding(holding, index) for index, holding in enumerate(holdings, start=1)]


def batch_get_quotes(holdings):
    market_groups = {}
    overrides = {}   # 证券代码 -> 手工钉住的净值（nav_override）
    for holding in holdings:
        market = holding.get("market", "CN")
        symbol = holding.get("证券代码")
        if not symbol:
            continue
        market_groups.setdefault(market, []).append(symbol)
        if holding.get("nav_override") not in (None, ""):
            try:
                overrides[str(symbol)] = float(holding["nav_override"])
            except (TypeError, ValueError):
                pass

    all_quotes = {}
    for market, symbols in market_groups.items():
        try:
            if market.upper() == "FUND":
                client = TencentFundClient()
                quotes = client.get_quotes(symbols)
            else:
                client = TencentQuoteClient()
                quotes = client.get_quotes(symbols, market)
            for quote in quotes:
                all_quotes[quote.get("Symbol", quote.get("original_symbol", ""))] = quote
        except Exception as e:
            for symbol in symbols:
                all_quotes[symbol] = {"error": str(e)}

    # 手工钉住的净值优先：境外份额/冷门基金按代码去抓会抓到别的份额（币种/类别不符）
    for symbol, nav in overrides.items():
        quote = all_quotes.get(symbol)
        if not isinstance(quote, dict):
            quote = {}
        quote.pop("error", None)
        quote["Current"] = nav
        quote.pop("PrevClose", None)     # 抓来的昨收同样属于错误份额，不能用
        quote["Symbol"] = symbol
        quote["override"] = True
        all_quotes[symbol] = quote

    return all_quotes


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
    """该市场当次是否值得上报（与 stock-portfolio-ledger/scripts/ledger.py 保持同一口径）。

    ① 报告日是该市场的交易日，或 ② 该市场最近一个交易日就是昨天（盘前对账刚收盘的那一场）。
    都不满足 → 休市中，不展示；否则长假期间会把长假前的旧行情当成「今日盈亏」天天重放。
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
        label = "盘前"
        us_status = "（隔夜）"
    elif current_time < time(21, 30):
        if not (cn_trading or hk_trading):
            show_markets = ["CN", "HK", "US", "FUND"]
            label = "非交易日"
        else:
            show_markets = [m for m, on in [("CN", cn_trading), ("HK", hk_trading)] if on]
            label = "A股交易时段"
        us_status = "（隔夜）"
    else:
        if not (cn_trading or hk_trading or us_trading):
            show_markets = ["CN", "HK", "US", "FUND"]
            label = "非交易日"
            us_status = "（隔夜）"
        else:
            show_markets = ["CN", "HK", "US", "FUND"]
            label = "美股交易时段"
            us_status = "（实时）" if us_trading else "（隔夜）"

    # 休市守门：长假期间该市场连续无新交易日 → 整段不展示，避免重放长假前的旧行情
    show_markets = [m for m in show_markets if _market_has_session(now, calendar, m)]

    visible_dates = [market_dates[code] for code in show_markets if market_dates.get(code)]
    summary_date = max(visible_dates) if visible_dates else now.strftime("%Y-%m-%d")

    return {
        "label": label,
        "date": summary_date,
        "market_dates": market_dates,
        "show_markets": show_markets,
        "us_status": us_status,
    }


def get_trading_period():
    now = get_beijing_time()
    calendar = query_trading_calendar(now.strftime("%Y-%m-%d"))
    return build_trading_period(now, calendar)


# ============================ 汇率 ============================
# 设计目标：任何单一接口改版/被墙/限频，都不该让对账单的人民币金额失真。
# 优先级：手动指定 > 多源实时（国内优先） > 本地缓存的上次成功值 > 静态兜底常量。
# 历史教训：旧实现在取数失败时**静默**回退到硬编码 7.23/0.91（真实 6.69/0.85），
# 让所有美元持仓的人民币金额虚高 8%，且没有任何告警——典型的静默错误。
FALLBACK_FX = {"HKD_TO_CNY": 0.8528, "USD_TO_CNY": 6.6926}  # 静态兜底，会过期，最后一道防线
FX_CACHE_PATH = os.path.expanduser("~/.cache/hermes-stock-ledger/fx_last_good.json")

# 合理区间：落在外面的取值判为「接口坏了/换格式了」，丢弃而不是写进账单
_FX_SANE_RANGE = {"USD_TO_CNY": (5.0, 10.0), "HKD_TO_CNY": (0.6, 1.3)}
# 多源交叉校验：同为即期的两个源差异超过 1% 就告警（接口静默改版的典型信号）
_FX_DIVERGENCE_WARN = 0.01


def _fx_coerce(key, value):
    """校验并归一化汇率：不合法（缺值/非数字/超出合理区间）返回 None。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    lo, hi = _FX_SANE_RANGE[key]
    return round(number, 4) if lo <= number <= hi else None


def _fx_majority(observations):
    """多数票：取与最多其它源一致的那个取值（打平则用列表里最靠前的）。

    单个源「照常应答但内容已变」是历史上最贵的故障（8% 静默偏差），
    多源表决能把这种单点坏源投出去，而不是盲信排第一的那个。
    """
    best = None
    for name, kind, value in observations:
        votes = sum(1 for _, _, other in observations
                    if other and abs(other - value) / value <= _FX_DIVERGENCE_WARN)
        if best is None or votes > best[0]:
            best = (votes, name, value)
    return best  # (票数, 来源名, 取值)


def _fx_sina():
    """新浪外汇：国内直连、亚秒级（实测 ~0.03s），美元/港元一次取全。"""
    resp = requests.get(
        "https://hq.sinajs.cn/list=fx_susdcny,fx_shkdcny",
        headers={"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"},
        timeout=5,
    )
    resp.encoding = "gbk"
    out = {}
    for line in resp.text.strip().splitlines():
        if "=" not in line or '"' not in line:
            continue
        key = "USD_TO_CNY" if "susdcny" in line else "HKD_TO_CNY"
        out[key] = float(line.split('"')[1].split(",")[1])
    if not out:
        raise ValueError("新浪外汇返回为空")
    return out


def _fx_eastmoney():
    """东方财富日线收盘：国内大厂源，但只覆盖美元/人民币（实测无 USDHKD/HKDCNH）。"""
    resp = requests.get(
        "https://push2his.eastmoney.com/api/qt/stock/kline/get",
        params={"secid": "133.USDCNH", "fields1": "f1", "fields2": "f51,f53",
                "klt": "101", "fqt": "1", "end": "20500101", "lmt": "1"},
        headers={"Referer": "https://quote.eastmoney.com/", "User-Agent": "Mozilla/5.0"},
        timeout=5,
    )
    klines = (resp.json().get("data") or {}).get("klines") or []
    if not klines:
        raise ValueError("东方财富未返回 K 线")
    return {"USD_TO_CNY": float(klines[-1].split(",")[-1])}


def _fx_frankfurter():
    """ECB 参考汇率（境外）。旧域名 api.frankfurter.app 已 301 停用，
    新地址 api.frankfurter.dev/v1（多一层 /v1，参数 from/to → base/symbols）。"""
    resp = requests.get("https://api.frankfurter.dev/v1/latest",
                        params={"base": "USD", "symbols": "CNY,HKD"}, timeout=5)
    rates = resp.json()["rates"]
    return {"USD_TO_CNY": float(rates["CNY"]),
            "HKD_TO_CNY": float(rates["CNY"]) / float(rates["HKD"])}


def _fx_cfets():
    """中国货币网（CFETS）人民币汇率中间价：国内官方源。
    ⚠️ 这是每交易日 9:15 的定盘【中间价】，与即期收盘（银行估值口径）可差 0.5% 以上，
    因此排在即期源之后，只当国内最后一条通道，不参与即期交叉校验。"""
    resp = requests.get(
        "https://www.chinamoney.com.cn/r/cms/www/chinamoney/data/fx/ccpr.json",
        headers={"User-Agent": "Mozilla/5.0"}, timeout=5,
    )
    out = {}
    for rec in resp.json().get("records") or []:
        key = {"USD/CNY": "USD_TO_CNY", "HKD/CNY": "HKD_TO_CNY"}.get(rec.get("vrtEName"))
        if key:
            out[key] = float(rec["price"])
    if not out:
        raise ValueError("CFETS 未返回美元/港元中间价")
    return out


# (来源名, 取数函数, 口径)  —— 按可靠性排序，即期源在前
_FX_SOURCES = (
    ("sina", _fx_sina, "spot"),            # 国内 · 即期 · 双币种
    ("eastmoney", _fx_eastmoney, "spot"),  # 国内 · 即期 · 仅美元
    ("frankfurter", _fx_frankfurter, "spot"),  # 境外 ECB · 即期 · 双币种
    ("cfets", _fx_cfets, "fixing"),        # 国内官方 · 中间价 · 双币种
)


def _load_fx_cache():
    try:
        with open(FX_CACHE_PATH, "r", encoding="utf-8") as f:
            cached = json.load(f)
        return cached if cached.get("rates") else None
    except Exception:
        return None


def _save_fx_cache(rates, sources):
    try:
        os.makedirs(os.path.dirname(FX_CACHE_PATH), exist_ok=True)
        with open(FX_CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump({"rates": rates, "sources": sources,
                       "fetched_at": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M:%S")},
                      f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get_exchange_rates(manual_usd=None, manual_hkd=None):
    """手动指定 > 多源实时（国内优先） > 本地缓存 > 静态兜底；缺值与多源分歧都会告警。"""
    resolved, sources, observations, failures = {}, {}, {}, []

    if manual_usd is not None:
        resolved["USD_TO_CNY"] = round(float(manual_usd), 4)
        sources["USD_TO_CNY"] = "手动指定"
        log(f"ℹ️ 使用手动指定的 USD/CNY 汇率: {manual_usd}")
    if manual_hkd is not None:
        resolved["HKD_TO_CNY"] = round(float(manual_hkd), 4)
        sources["HKD_TO_CNY"] = "手动指定"
        log(f"ℹ️ 使用手动指定的 HKD/CNY 汇率: {manual_hkd}")

    # 1. 多源实时取数：全跑一遍（不做提前退出），收集表决样本
    for name, fetch, kind in _FX_SOURCES:
        try:
            got = fetch() or {}
        except Exception as exc:
            failures.append(f"{name}({type(exc).__name__})")
            continue
        for key in ("USD_TO_CNY", "HKD_TO_CNY"):
            value = _fx_coerce(key, got.get(key))
            if value is not None:
                observations.setdefault(key, []).append((name, kind, value))

    # 2. 定值：即期源多数票表决（没有即期样本才退用中间价），分歧如实告警
    for key, obs in observations.items():
        if key in resolved:
            continue
        spot = [o for o in obs if o[1] == "spot"]
        pool = spot or obs
        pick = _fx_majority(pool)
        if pick is None:
            continue
        votes, name, value = pick
        resolved[key] = value
        sources[key] = name
        values = [v for _, _, v in pool]
        spread = (max(values) - min(values)) / min(values) if values else 0
        if len(pool) > 1 and spread > _FX_DIVERGENCE_WARN:
            detail = "、".join(f"{n}={v}" for n, _, v in pool)
            log(f"⚠️ 汇率多源分歧：{key} {detail}（离散度 {spread:.2%}），"
                f"账单采用 {name}={value}（{votes}/{len(pool)} 票）")

    if resolved:
        _save_fx_cache(resolved, sources)

    # 3. 缺值兜底：本地缓存的上次成功值 → 静态常量
    missing = [k for k in ("USD_TO_CNY", "HKD_TO_CNY") if k not in resolved]
    if missing:
        cached = _load_fx_cache()
        if cached:
            for key in list(missing):
                value = _fx_coerce(key, (cached.get("rates") or {}).get(key))
                if value is not None:
                    resolved[key] = value
                    sources[key] = f"缓存@{cached.get('fetched_at')}"
                    missing.remove(key)
        for key in missing:
            resolved[key] = FALLBACK_FX[key]
            sources[key] = "静态兜底"
        log(f"⚠️ 实时汇率取数不完整（失败通道 {', '.join(failures) or '无'}），已降级为："
            f"{'、'.join(f'{k}←{sources[k]}' for k in ('USD_TO_CNY', 'HKD_TO_CNY'))}"
            " —— 外币持仓的人民币金额可能失真，请检查网络，或用 --usd-cny/--hkd-cny 显式指定")

    fixing_keys = [k for k, s in sources.items() if s == "cfets"]
    if fixing_keys:
        log(f"ℹ️ 汇率 {'、'.join(fixing_keys)} 取自 CFETS 中间价（定盘口径，与即期约差 0.5%）")

    return resolved


def build_comment(today_pct):
    pct = round(today_pct, 2)
    if pct >= 5:
        return "大涨"
    if pct >= 2:
        return "上涨"
    if pct <= -5:
        return "大跌"
    if pct <= -2:
        return "下跌"
    return "横盘"


def build_market_data(us_status):
    market_data = {
        "CN": {"name": "A股", "pnl": 0.0, "stocks": [], "unit": "元", "status": ""},
        "HK": {"name": "港股", "pnl": 0.0, "stocks": [], "unit": "港元", "status": ""},
        "US": {
            "name": "美股",
            "pnl": 0.0,
            "stocks": [],
            "unit": "美元",
            "status": "（隔夜）",
        },
        "FUND": {"name": "基金", "pnl": 0.0, "stocks": [], "unit": "元", "status": ""},
    }
    market_data["US"]["status"] = us_status
    return market_data


def build_stock_entry(holding, quote, exchange_rates=None):
    name = holding["证券名称"]
    count = holding["持仓数量"]
    cost = holding["成本价"]
    # ---- 实际成本法 ----
    # 成本价已改为「实际买入价」（不摊薄卖出盈亏），历史卖出盈亏单独放在 realized_pnl
    realized = float(holding.get("realized_pnl") or 0.0)
    cost_basis = holding.get("成本口径")
    remark = holding.get("备注")

    # 基金板块按人民币记账；美元/港币份额需折汇（HK/US 由市场级汇率统一折算，此处不管）
    is_fund = str(holding.get("market", "")).upper() == "FUND"
    fx = 1.0
    if is_fund:
        ccy = str(holding.get("currency") or "CNY").upper()
        if holding.get("fx_rate"):
            try:
                fx = float(holding["fx_rate"])
            except (TypeError, ValueError):
                fx = 1.0
        elif ccy != "CNY" and exchange_rates:
            fx = float(exchange_rates.get(f"{ccy}_TO_CNY") or 1.0)

    common = {
        "shares": count,
        "cost": round(cost, 4),
        "cost_amount": round(cost * count * fx, 2),
        "realized_pnl": round(realized * fx, 2),
        "cost_basis": cost_basis,
        "remark": remark,
        "fx_rate": fx,
    }

    # ---- 净值可信度守门：防止「按代码抓错份额」把假亏损灌进合计 ----
    cur_ccy = str(holding.get("currency") or "CNY").upper()
    excluded_from_pnl = bool(holding.get("exclude_from_pnl"))
    unreliable = None
    if is_fund and cur_ccy != "CNY" and holding.get("nav_override") in (None, ""):
        unreliable = (f"{cur_ccy} 份额：按代码抓净值会抓到别的份额，"
                      "需在持仓里手工填 nav_override")
    if unreliable:
        entry = {
            "name": name,
            "today_pnl": 0.0,
            "today_pct": 0.0,
            "total_pct": 0.0,
            "comment": f"⚠️ {unreliable}",
            "current": None,
            "market_value": None,
            "pos_pnl_amt": None,
            "cum_pnl_amt": None,
            "cum_pct": None,
        }
        entry.update(common)
        return entry

    if quote and "error" not in quote and "Current" in quote and quote["Current"] is not None:
        curr = float(quote["Current"])
        prev = float(quote.get("PrevClose", curr))
        market_value = curr * count * fx
        if excluded_from_pnl:
            entry = {
                "name": name,
                "today_pnl": 0.0,
                "today_pct": 0.0,
                "total_pct": None,
                "comment": "⚠️ 赠与/待核资产：展示市值，不计入盈亏与收益率",
                "current": round(curr, 4),
                "market_value": round(market_value, 2),
                "pos_pnl_amt": None,
                "cum_pnl_amt": None,
                "cum_pct": None,
            }
            entry.update(common)
            return entry
        today_pnl = (curr - prev) * count * fx
        today_pct = calc_today_pct(curr, prev)
        total_pct = calc_total_pct(curr, cost)
        pos_pnl_amt = (curr - cost) * count * fx   # 持仓浮盈
        cum_pnl_amt = pos_pnl_amt + realized * fx  # 累计总盈亏（含已实现）
        cost_amount = cost * count * fx
        cum_pct = (cum_pnl_amt / cost_amount * 100) if cost_amount else 0.0
        entry = {
            "name": name,
            "today_pnl": today_pnl,
            "today_pct": today_pct,
            "total_pct": total_pct,
            "comment": ("手工净值" if quote.get("override") else build_comment(today_pct)),
            # 实际成本法字段
            "current": round(curr, 4),
            "market_value": round(market_value, 2),
            "pos_pnl_amt": round(pos_pnl_amt, 2),
            "cum_pnl_amt": round(cum_pnl_amt, 2),
            "cum_pct": round(cum_pct, 2),
        }
        entry.update(common)
        return entry

    error_msg = quote.get("error", "获取超时") if quote else "获取超时"
    entry = {
        "name": name,
        "today_pnl": 0.0,
        "today_pct": 0.0,
        "total_pct": 0.0,
        "comment": error_msg,
        "current": None,
        "market_value": None,
        "pos_pnl_amt": None,
        "cum_pnl_amt": None,
        "cum_pct": None,
    }
    entry.update(common)
    return entry


def calculate_market_data(holdings, show_markets, all_quotes, us_status, exchange_rates=None):
    market_data = build_market_data(us_status)
    active_holdings = [h for h in holdings if h["market"] in show_markets]

    for holding in active_holdings:
        symbol = holding["证券代码"]
        market = holding["market"]
        quote = all_quotes.get(symbol)
        stock_entry = build_stock_entry(holding, quote, exchange_rates)
        market_data[market]["stocks"].append(stock_entry)
        market_data[market]["pnl"] += stock_entry["today_pnl"]

    return market_data


def calculate_total_cny(market_data, exchange_rates, exclude_markets=()):
    """当日合计只统计「在报告日确实产生了行情」的市场；休市市场（取数日仍是旧的）不计入。"""
    excluded = set(exclude_markets)
    return (
        (0.0 if "CN" in excluded else market_data["CN"]["pnl"])
        + (0.0 if "HK" in excluded else market_data["HK"]["pnl"] * exchange_rates["HKD_TO_CNY"])
        + (0.0 if "US" in excluded else market_data["US"]["pnl"] * exchange_rates["USD_TO_CNY"])
        + (0.0 if "FUND" in excluded else market_data["FUND"]["pnl"])
    )


def build_output_data(period_info, market_data, exchange_rates):
    market_dates = period_info.get("market_dates") or {}
    summary_date = period_info["date"]
    # 休市市场守门：取数日 != 报告主日期的市场（长假/休市）不计入「今日盈亏」合计，
    # 否则长假期间 A股/基金的旧行情会天天被当成当日盈亏汇总进去。
    stale_markets = [
        code for code in MARKET_ORDER
        if market_dates.get(code) and market_dates[code] != summary_date
    ]
    total_cny = calculate_total_cny(market_data, exchange_rates, exclude_markets=stale_markets)
    total_cum_cny = 0.0       # 全市场累计总盈亏（人民币，含已实现）
    total_realized_cny = 0.0  # 全市场已实现盈亏（人民币）
    output_data = {
        "summary": {
            "date": summary_date,
            "period": period_info["label"],
            "total_pnl_cny": round(total_cny, 2),
            "exchange_rates": exchange_rates,
            "market_dates": market_dates,
            "stale_markets": stale_markets,
        },
        "markets": {},
    }

    for market_code in MARKET_ORDER:
        market = market_data[market_code]
        if not market["stocks"]:
            continue

        pnl_val = round(market["pnl"], 2)
        market_pnl_cny = pnl_val
        pnl_rate = 1.0
        if market_code == "HK":
            pnl_rate = exchange_rates["HKD_TO_CNY"]
            market_pnl_cny = round(pnl_val * pnl_rate, 2)
        elif market_code == "US":
            pnl_rate = exchange_rates["USD_TO_CNY"]
            market_pnl_cny = round(pnl_val * pnl_rate, 2)

        holdings = []
        cum_amt = 0.0          # 累计总盈亏（原币，含已实现）
        realized_amt = 0.0     # 已实现盈亏（原币）
        for stock in sorted(market["stocks"], key=lambda x: x["today_pnl"], reverse=True):
            stock_data = dict(stock)
            stock_data["market"] = market_code
            stock_data["market_name"] = market["name"]
            stock_data["unit"] = market["unit"]
            stock_data["today_pnl_cny"] = round(stock["today_pnl"] * pnl_rate, 2)
            if stock.get("cum_pnl_amt") is not None:
                stock_data["cum_pnl_cny"] = round(stock["cum_pnl_amt"] * pnl_rate, 2)
                cum_amt += stock["cum_pnl_amt"]
                realized_amt += stock.get("realized_pnl") or 0.0
            else:
                stock_data["cum_pnl_cny"] = None
            holdings.append(stock_data)

        output_data["markets"][market_code] = {
            "name": market["name"],
            "date": period_info["market_dates"][market_code],
            "status": market["status"],
            "pnl": pnl_val,
            "pnl_cny": market_pnl_cny,
            "unit": market["unit"],
            # 实际成本法：累计总盈亏 = 持仓浮盈 + 已实现盈亏
            "cum_pnl": round(cum_amt, 2),
            "cum_pnl_cny": round(cum_amt * pnl_rate, 2),
            "realized_pnl": round(realized_amt, 2),
            "realized_pnl_cny": round(realized_amt * pnl_rate, 2),
            "holdings": holdings,
        }
        if market_code in stale_markets:
            note = f"数据截至 {market_dates[market_code]}·休市中，未计入当日盈亏"
            prev_status = (market.get("status") or "").strip("（）")
            output_data["markets"][market_code]["status"] = (
                f"（{prev_status}·{note}）" if prev_status else f"（{note}）"
            )
        total_cum_cny += cum_amt * pnl_rate
        total_realized_cny += realized_amt * pnl_rate

    output_data["summary"]["cum_pnl_cny"] = round(total_cum_cny, 2)
    output_data["summary"]["realized_pnl_cny"] = round(total_realized_cny, 2)

    return output_data


def log(message):
    """诊断信息一律走 stderr；**stdout 只承载对账单本身**（markdown 或 JSON）。

    这样 `--json > f` 拿到的是干净可解析的 JSON。历史坑：告警打在 stdout 上，
    按文档用 `2>/dev/null` 根本挡不住，JSON 文件头被污染、解析直接失败。
    """
    print(message, file=sys.stderr, flush=True)


# ===================== 持仓快照：gist 是唯一真实来源 =====================
# 本地 portfolio.json 只是 gist 的快照。任何取用持仓的入口都必须先同步，
# 否则会拿陈旧快照出账——实例：本地快照曾落后 gist 4 个半月而无人察觉。
def _resolve_default_sync_script() -> str:
    env_override = os.environ.get("PORTFOLIO_SYNC_SCRIPT")
    if env_override:
        return os.path.expanduser(env_override)
    # packages/invest_core/src/invest_core/portfolio_ledger.py -> repo root -> skills/stock-portfolio-ledger/scripts/
    repo_root = Path(__file__).resolve().parents[4]
    candidate = repo_root / "skills" / "stock-portfolio-ledger" / "scripts" / "sync_portfolio_from_gist.py"
    return str(candidate)


SNAPSHOT_SYNC_SCRIPT = _resolve_default_sync_script()
SNAPSHOT_STALE_HOURS = 72


def sync_portfolio_snapshot(skip=False, out_path=None):
    """把本地快照与 gist（唯一真实来源）对齐。失败不中断，但会明确告警。

    - 复用现成的 sync_portfolio_from_gist.py（自带 gh api → raw 回退、字段校验、
      旧文件备份、原子写入），避免在这里再写一份同步逻辑。
    - 通过环境变量 / 仓库根 `.env` 中的 `PORTFOLIO_GIST_ID`（或 `PORTFOLIO_GIST_URL`）指定远端源；
      未配置时跳过远端同步，直接使用本地快照。
    - `PORTFOLIO_NO_SYNC=1` 或 skip=True 可跳过（单元测试 / 离线）。
    """
    from invest_core.config import get_env_var

    if skip or os.environ.get("PORTFOLIO_NO_SYNC"):
        log("ℹ️ 已跳过 gist 同步，直接使用本地快照（其时效性无法保证）")
        return False
    gist_id = get_env_var("PORTFOLIO_GIST_ID")
    gist_url = get_env_var("PORTFOLIO_GIST_URL")
    if not gist_id and not gist_url:
        log("ℹ️ 未配置 PORTFOLIO_GIST_ID / PORTFOLIO_GIST_URL，跳过 gist 同步，直接使用本地快照")
        return False
    if not os.path.exists(SNAPSHOT_SYNC_SCRIPT):
        log(f"⚠️ 找不到 gist 同步脚本 {SNAPSHOT_SYNC_SCRIPT} —— 本次使用本地快照；"
            "可用 PORTFOLIO_SYNC_SCRIPT 指定路径，或用 --no-sync 显式跳过")
        return False
    cmd = [sys.executable, SNAPSHOT_SYNC_SCRIPT]
    if gist_id:
        cmd.extend(["--gist-id", gist_id])
    if gist_url:
        cmd.extend(["--url", gist_url])
    gist_user = get_env_var("PORTFOLIO_GIST_USER")
    if gist_user:
        cmd.extend(["--gist-user", gist_user])
    gist_filename = get_env_var("PORTFOLIO_GIST_FILENAME")
    if gist_filename:
        cmd.extend(["--filename", gist_filename])
    if out_path:
        cmd.extend(["--out", str(out_path)])
    result = subprocess.run(cmd, capture_output=True, text=True)
    out = [ln for ln in (result.stdout or "").strip().splitlines() if ln.strip()]
    if result.returncode == 0:
        log(f"🔄 持仓快照已与 gist 对齐：{out[-1] if out else 'ok'}")
        return True
    err = [ln for ln in (result.stderr or result.stdout or "").strip().splitlines() if ln.strip()]
    log(f"⚠️ gist 同步失败（退出码 {result.returncode}）：{err[-1] if err else '无输出'}")
    log("   本次仍使用本地快照 —— 若它已过期，账单反映的就是旧持仓")
    return False


def describe_snapshot(portfolio):
    """显式打印「这一版持仓是什么时候的」，让快照陈旧可见而不是隐形。"""
    stamp = str(portfolio.get("last_updated") or "未知")
    age_txt = ""
    try:
        stamp_dt = datetime.strptime(stamp, "%Y-%m-%d %H:%M")
        hours = (get_beijing_time().replace(tzinfo=None) - stamp_dt).total_seconds() / 3600
        age_txt = f"（{hours:.1f} 小时前）"
        if hours > SNAPSHOT_STALE_HOURS:
            log(f"⚠️ 持仓快照已 {hours / 24:.1f} 天未更新 —— 账单可能是旧持仓，"
                "请确认 gist 是否已改、或同步是否一直失败")
    except (ValueError, TypeError):
        age_txt = "（时间戳无法解析）"
    count = len(portfolio.get("holdings") or [])
    log(f"📌 持仓快照 last_updated={stamp}{age_txt}，共 {count} 条")


def build_ledger_data(portfolio_path, sync=True):
    sync_portfolio_snapshot(skip=not sync, out_path=os.path.expanduser(str(portfolio_path)))
    exchange_rates = get_exchange_rates()
    portfolio = load_portfolio(portfolio_path)
    describe_snapshot(portfolio)
    holdings = normalize_portfolio(portfolio)
    period_info = get_trading_period()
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


def build_ledger_data_from_portfolio(portfolio):
    exchange_rates = get_exchange_rates()
    holdings = normalize_portfolio(portfolio)
    period_info = get_trading_period()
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
