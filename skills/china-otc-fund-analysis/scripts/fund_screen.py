#!/usr/bin/env python3
"""场外基金清盘风险筛查（数据源：Eastmoney 天天基金公开接口，无需凭证）。

用法:
  python3 fund_screen.py --codes 110011,005827,161725
  python3 fund_screen.py --portfolio              # 读 portfolio.json 里 market=="FUND" 的条目
  python3 fund_screen.py --portfolio --nav        # 额外批量取净值，算市值/盈亏
  python3 fund_screen.py --portfolio --json

铁律: ENDNAV 是上一季末的基金整体规模 —— 输出一律带截止日，结论里必须标注。
判定「发起式」读基金全称（本脚本会打印），只看简称会漏掉改名后的发起式基金。
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date

HDR = {"User-Agent": "Mozilla/5.0", "Referer": "https://fund.eastmoney.com/"}
BASIC = "https://fundmobapi.eastmoney.com/FundMNewApi/FundMNNBasicInformation"
NAVINFO = "https://fundmobapi.eastmoney.com/FundMNewApi/FundMNFInfo"
F10 = "https://fundf10.eastmoney.com/jbgk_{code}.html"
try:
    from invest_core.config import get_portfolio_path
    DEFAULT_PORTFOLIO = str(get_portfolio_path())
except Exception:  # noqa: BLE001
    DEFAULT_PORTFOLIO = os.path.join(
        os.path.expanduser(os.environ.get("INVEST_DATA_DIR", "~/.local/share/agent-skills/invest")),
        "portfolio.json",
    )

TH_TRIGGER = 5e7   # 5000 万：连续 60 个工作日触发
TH_SPONSOR = 2e8   # 2 亿：发起式满三年自动终止


def _get_json(url, tries=3):
    """间歇性 RemoteDisconnected 很常见 —— 重试即可，别据此判定接口不可用。"""
    last = None
    for _ in range(tries):
        try:
            return json.load(urllib.request.urlopen(
                urllib.request.Request(url, headers=HDR), timeout=15))
        except Exception as exc:
            last = exc
            time.sleep(1.5)
    raise RuntimeError("取数失败: %s -> %s" % (url, last))


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def add_years(iso, n=3):
    y, m, d = (int(p) for p in iso.split("-")[:3])
    try:
        return date(y + n, m, d)
    except ValueError:          # 2/29
        return date(y + n, m, 28)


def basic(code):
    q = urllib.parse.urlencode({"FCODE": code, "deviceid": "1", "plat": "Android",
                                "product": "EFund", "version": "6.2.8"})
    d = (_get_json(BASIC + "?" + q) or {}).get("Datas") or {}
    if not d:
        return None
    return {"code": code, "name": (d.get("SHORTNAME") or "").strip(),
            "type": d.get("FTYPE"), "estab": d.get("ESTABDATE"),
            "scale": _num(d.get("ENDNAV")), "scale_asof": d.get("FEGMRQ"),
            "company": d.get("JJGS")}


def fullname(code):
    """f10 基本概况页 → 基金全称（判定发起式的可靠依据）+ 份额规模。"""
    try:
        html = urllib.request.urlopen(
            urllib.request.Request(F10.format(code=code), headers=HDR),
            timeout=15).read().decode("utf-8", "ignore")
    except Exception:
        return {}
    txt = re.sub(r"\|+", "|", re.sub(r"<[^>]+>", "|", html))
    out = {}
    for key, field in (("基金全称", "full"), ("份额规模", "shares")):
        m = re.search(key + r"\s*\|+\s*([^|]{0,140})", txt)
        if m:
            out[field] = m.group(1).strip()
    return out


def navs(codes):
    """批量取最新净值 —— 一次调用拿全组合。"""
    q = urllib.parse.urlencode({"pageIndex": 1, "pageSize": 50, "plat": "Android",
                                "appType": "ttjj", "product": "EFund", "Version": "1",
                                "deviceid": "1", "Fcodes": ",".join(codes)})
    out = {}
    for row in (_get_json(NAVINFO + "?" + q) or {}).get("Datas", []):
        n = _num(row.get("NAV"))
        if n:
            out[row.get("FCODE")] = {"nav": n, "pdate": row.get("PDATE")}
    return out


def grade(rec):
    """→ (等级, 说明)。阈值=内地公募口径；规模截至上季末，结论必须带截止日。"""
    scale, estab = rec.get("scale"), rec.get("estab")
    sponsor = "发起" in "%s %s" % (rec.get("name", ""), rec.get("full", ""))
    if scale is None:
        return "⚪", "规模未知（接口无返回，需人工核对季报）"
    if sponsor and estab:
        deadline = add_years(estab, 3)
        left = (deadline - date.today()).days
        if scale < TH_SPONSOR:
            return "🔴", "发起式：%s 满三年，规模 %.2f 亿 < 2 亿 → 届时自动终止（剩 %d 天）" % (
                deadline, scale / 1e8, left)
        return "🟢", "发起式：%s 满三年，规模 %.2f 亿 ≥ 2 亿" % (deadline, scale / 1e8)
    if scale < TH_TRIGGER:
        return "🔴", "规模 %.2f 亿 < 5000 万，连续 60 个工作日即触发" % (scale / 1e8)
    if scale < TH_SPONSOR:
        return "🟠", "规模 %.2f 亿，落在 5000 万~2 亿警戒带" % (scale / 1e8)
    if scale <= TH_SPONSOR * 1.1:
        return "🟡", "规模 %.2f 亿，贴着 2 亿下限" % (scale / 1e8)
    return "🟢", "规模 %.2f 亿" % (scale / 1e8)


def load_portfolio(path):
    with open(os.path.expanduser(path), encoding="utf-8") as fh:
        data = json.load(fh)
    rows = []
    for h in data.get("holdings", []):
        if str(h.get("market", "")).upper() == "FUND":
            rows.append((str(h.get("证券代码")), _num(h.get("持仓数量")), _num(h.get("成本价"))))
    return rows


def main():
    ap = argparse.ArgumentParser(description="场外基金清盘风险筛查")
    ap.add_argument("--codes", help="逗号分隔的 6 位基金代码")
    ap.add_argument("--portfolio", action="store_true",
                    help="读 portfolio.json 中 market==FUND 的条目")
    ap.add_argument("--portfolio-path", default=DEFAULT_PORTFOLIO)
    ap.add_argument("--nav", action="store_true", help="批量取最新净值并算市值/盈亏")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    holdings = {}
    if args.portfolio:
        for code, shares, cost in load_portfolio(args.portfolio_path):
            holdings[code] = (shares, cost)
        codes = list(holdings)
    elif args.codes:
        codes = [c.strip() for c in args.codes.split(",") if c.strip()]
    else:
        ap.error("需要 --codes 或 --portfolio")

    nav_map = navs(codes) if args.nav else {}
    records = []
    for code in codes:
        rec = basic(code)
        if rec is None:
            records.append({"code": code, "error": "接口无返回"})
            continue
        rec.update(fullname(code))
        rec["grade"], rec["why"] = grade(rec)
        if code in holdings and code in nav_map:
            shares, cost = holdings[code]
            rec["nav"] = nav_map[code]["nav"]
            rec["nav_date"] = nav_map[code]["pdate"]
            if shares:
                rec["value"] = shares * rec["nav"]
                if cost:
                    rec["cost"] = shares * cost
                    rec["pnl"] = rec["value"] - rec["cost"]
                    rec["pnl_pct"] = (rec["value"] / rec["cost"] - 1.0) * 100.0
        records.append(rec)

    if args.json:
        print(json.dumps(records, ensure_ascii=False, indent=1))
        return 0

    asof = ", ".join(sorted({r.get("scale_asof") for r in records if r.get("scale_asof")}))
    print("场外基金清盘风险筛查（规模数据截止：%s —— 下一季报披露后需复核）\n"
          % (asof or "未知"))
    for r in records:
        if r.get("error"):
            print("⚪ %s  %s" % (r["code"], r["error"]))
            continue
        line = "%s %s %s  %s" % (r["grade"], r["code"], r["name"], r["why"])
        if "value" in r:
            line += "  | 市值 %,.0f" % r["value"]
            if "pnl" in r:
                line += " 盈亏 %+,.0f (%+.1f%%)" % (r["pnl"], r["pnl_pct"])
        print(line)
        if r.get("full"):
            print("     全称: %s" % r["full"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
