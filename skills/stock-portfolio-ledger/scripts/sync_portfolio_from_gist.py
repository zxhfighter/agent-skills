#!/usr/bin/env python3
"""从 GitHub Gist 同步持仓清单到本地 portfolio.json。

通过 CLI 参数或环境变量 / 仓库根 `.env` 指定远端 Gist：
    PORTFOLIO_GIST_ID=<your-gist-id>
    PORTFOLIO_GIST_USER=<github-username>        # 可选，用于 raw URL 回退
    PORTFOLIO_GIST_FILENAME=portfolio.json       # 可选，默认 portfolio.json

用法：
    # 使用 .env / 环境变量中的 PORTFOLIO_GIST_ID 同步到默认本地路径
    python3 sync_portfolio_from_gist.py

    # 显式传入 gist id 与输出路径
    python3 sync_portfolio_from_gist.py --gist-id <gist_id> --out ~/.local/share/agent-skills/invest/portfolio.json

    # 只检查差异，不写入（dry-run）
    python3 sync_portfolio_from_gist.py --gist-id <gist_id> --dry-run

退出码：
    0 = 成功（已同步或无需同步）
    1 = 参数缺失或拉取/校验失败（本地文件保持不变）
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

try:
    from invest_core.config import get_env_var, get_portfolio_path
except Exception:  # noqa: BLE001
    def get_env_var(key: str, default: str | None = None) -> str | None:
        val = os.environ.get(key)
        return val.strip() if val and val.strip() else default

    def get_portfolio_path() -> Path:
        return Path(os.environ.get("INVEST_DATA_DIR", "~/.local/share/agent-skills/invest")).expanduser() / "portfolio.json"

DEFAULT_FILENAME = "portfolio.json"
DEFAULT_OUT = get_portfolio_path()

REQUIRED_KEYS = ("证券代码", "证券名称", "持仓数量", "成本价", "market")
VALID_MARKETS = {"CN", "HK", "US", "FUND"}
# 可选字段：均原样透传（实际成本法用）
OPTIONAL_FIELDS = ("成本口径", "realized_pnl", "备注", "currency", "account", "stop_loss", "exclude_from_pnl")


def repair_markets(remote: dict, prev_local: dict) -> tuple[list, list]:
    """为缺失 market 的持仓，按证券代码从上一版本地文件回填 market。

    仅在能唯一确定时回填（同一代码在本地只对应一个 market），否则列为待人工修复。
    返回 (已回填列表, 未能修复列表)。
    """
    idx: dict[str, set] = {}
    for h in (prev_local or {}).get("holdings", []):
        if h.get("market"):
            idx.setdefault(str(h.get("证券代码")), set()).add(h["market"])

    repaired, unfixed = [], []
    for h in remote.get("holdings", []):
        if h.get("market"):
            continue
        cands = idx.get(str(h.get("证券代码")), set())
        if len(cands) == 1:
            h["market"] = next(iter(cands))
            repaired.append((h.get("证券名称"), str(h.get("证券代码")), h["market"]))
        else:
            unfixed.append((h.get("证券名称"), str(h.get("证券代码")), f"本地候选={sorted(cands) or '无记录'}"))
    return repaired, unfixed


def _curl_raw(url: str, timeout: int) -> str:
    """用 curl 取纯文本（走系统代理；东财一类端点会拒 urllib）。"""
    res = subprocess.run(
        ["curl", "-sL", "--max-time", str(timeout), "-H", "User-Agent: hermes-portfolio-sync", url],
        capture_output=True, text=True,
    )
    if not res.stdout.strip():
        proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"https": proxy} if proxy else {})
        )
        req = urllib.request.Request(url, headers={"User-Agent": "hermes-portfolio-sync"})
        with opener.open(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8")
    return res.stdout


def _build_raw_url(url: str | None, gist_id: str | None, gist_user: str | None) -> str | None:
    if url:
        return url
    if gist_id and gist_user:
        return f"https://gist.githubusercontent.com/{gist_user}/{gist_id}/raw"
    return None


def fetch_gist(
    url: str | None = None,
    timeout: int = 30,
    *,
    gist_id: str | None = None,
    gist_user: str | None = None,
    filename: str = DEFAULT_FILENAME,
) -> tuple[dict, str]:
    """拉取 gist 持仓内容，返回 (payload, 来源)。

    ⚠️ 为什么不用裸 raw URL 作主通道：
       `gist.githubusercontent.com/<user>/<id>/raw` 走 CDN（cache-control: max-age=300），
       写入 gist 后最长 5 分钟内仍会返回旧副本（实测 `x-cache: HIT` + 内容过期），
       会让“刚修好的数据”读不到。注意 `Cache-Control: no-cache` 请求头对 CDN 无效。
     因此优先走 API（权威、不经 CDN），最后才回退 raw + 缓存破坏参数。
    """
    raw_url = _build_raw_url(url, gist_id, gist_user)
    if not gist_id and not raw_url:
        raise ValueError("未指定 Gist：请传 --gist-id / --url，或在环境变量 / .env 中设置 PORTFOLIO_GIST_ID")

    last_err: Exception | None = None

    if gist_id:
        # 1) gh CLI：权威且配额高（5000/h），本机已登录
        try:
            r = subprocess.run(
                ["gh", "api", f"gists/{gist_id}", "--jq", f'.files["{filename}"].content'],
                capture_output=True, text=True, timeout=timeout,
            )
            if r.returncode == 0 and r.stdout.strip():
                return json.loads(r.stdout), "gh api"
        except Exception as e:  # noqa: BLE001
            last_err = e

        # 2) 匿名 GitHub API（配额 60/h；cron 每天一次足够）
        try:
            raw = _curl_raw(f"https://api.github.com/gists/{gist_id}", timeout)
            node = json.loads(raw)
            files = node.get("files") or {}
            file_node = files.get(filename) or (next(iter(files.values())) if len(files) == 1 else None)
            if file_node and "content" in file_node:
                return json.loads(file_node["content"]), "github api"
        except Exception as e:  # noqa: BLE001
            last_err = e

    # 3) raw URL + 缓存破坏参数（换缓存键，绕过 CDN）
    if raw_url:
        try:
            sep = "&" if "?" in raw_url else "?"
            raw = _curl_raw(f"{raw_url}{sep}cb={int(time.time())}", timeout)
            return json.loads(raw), "raw(cache-busted)"
        except Exception as e:  # noqa: BLE001
            last_err = e

    raise RuntimeError(f"所有取数通道均失败：{last_err}")


def validate(data: dict) -> list[str]:
    """返回错误列表，空列表 = 通过。"""
    errs: list[str] = []
    if not isinstance(data, dict):
        return ["顶层不是 JSON 对象"]
    holdings = data.get("holdings")
    if not isinstance(holdings, list) or not holdings:
        return ["缺少非空的 holdings 数组"]

    for i, h in enumerate(holdings):
        for k in REQUIRED_KEYS:
            if k not in h:
                errs.append(f"holdings[{i}] 缺少字段 {k}: {json.dumps(h, ensure_ascii=False)}")
        mk = h.get("market")
        if mk not in VALID_MARKETS:
            errs.append(f"holdings[{i}] market 非法值 {mk!r}")
        qty = h.get("持仓数量")
        if not isinstance(qty, (int, float)) or qty == 0:
            errs.append(f"holdings[{i}] 持仓数量非数值或为 0: {qty!r}")
        if not isinstance(h.get("成本价"), (int, float)):
            errs.append(f"holdings[{i}] 成本价非数值: {h.get('成本价')!r}")
        # 实际成本法可选字段校验
        if "realized_pnl" in h and not isinstance(h["realized_pnl"], (int, float)):
            errs.append(f"holdings[{i}] realized_pnl 非数值: {h['realized_pnl']!r}")
        if "成本口径" in h and not isinstance(h["成本口径"], str):
            errs.append(f"holdings[{i}] 成本口径 非字符串")
        if h.get("成本价") is not None and h.get("成本价") == 0 and "成本口径" not in h:
            errs.append(f"holdings[{i}] 成本价为 0 但未声明 成本口径: {h.get('证券名称')}")

    # 重复代码检查（同一市场内）
    seen: dict[tuple, int] = {}
    for i, h in enumerate(holdings):
        key = (h.get("market"), str(h.get("证券代码")))
        if key in seen:
            errs.append(f"重复持仓：{key}（索引 {seen[key]} 与 {i}）")
        seen[key] = i
    return errs


def summarize(data: dict) -> str:
    from collections import Counter

    c = Counter(h.get("market") for h in data.get("holdings", []))
    order = ["CN", "HK", "US", "FUND"]
    parts = [f"{m}={c.get(m, 0)}" for m in order if c.get(m)]
    return f"共 {len(data.get('holdings', []))} 条 [{' | '.join(parts)}]  last_updated={data.get('last_updated')}"


def sync(
    url: str | None,
    out: Path,
    dry_run: bool = False,
    no_repair: bool = False,
    *,
    gist_id: str | None = None,
    gist_user: str | None = None,
    filename: str = DEFAULT_FILENAME,
) -> int:
    try:
        if gist_id or gist_user or filename != DEFAULT_FILENAME:
            remote, source = fetch_gist(url, gist_id=gist_id, gist_user=gist_user, filename=filename)
        else:
            remote, source = fetch_gist(url)
    except Exception as e:  # noqa: BLE001
        print(f"❌ 拉取 gist 失败：{e}", file=sys.stderr)
        return 1
    print(f"📡 取数通道: {source}")

    old_txt = out.read_text(encoding="utf-8") if out.exists() else ""
    prev_local = {}
    if old_txt:
        try:
            prev_local = json.loads(old_txt)
        except Exception:  # noqa: BLE001
            prev_local = {}

    # 实际成本法容错：手工维护的 gist 常漏字段，先从上一版本地文件回填 market
    if not no_repair:
        repaired, unfixed = repair_markets(remote, prev_local)
        for nm, code, mk in repaired:
            print(f"🔧 回填 market：{nm}({code}) → {mk}")
        for nm, code, why in unfixed:
            print(f"⚠️  无法回填 market：{nm}({code}) {why}", file=sys.stderr)

    errs = validate(remote)
    if errs:
        print(f"❌ 远端数据校验失败（{len(errs)} 项），本地文件未改动：", file=sys.stderr)
        for e in errs[:20]:
            print(f"   - {e}", file=sys.stderr)
        return 1

    new_txt = json.dumps(remote, ensure_ascii=False, indent=2) + "\n"

    print(f"远端: {summarize(remote)}")
    if old_txt:
        try:
            print(f"本地: {summarize(json.loads(old_txt))}")
        except Exception:  # noqa: BLE001
            print("本地: (无法解析现有文件)")

    if old_txt.strip() == new_txt.strip():
        print("✅ 本地已是最新，无需写入。")
        return 0

    if dry_run:
        print("🔎 dry-run：检测到差异，未写入。")
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        bak = _unique_backup_path(out)
        shutil.copy2(out, bak)
        print(f"🗂  已备份旧文件 → {bak.name}")

    _atomic_write_text(out, new_txt)
    print(f"✅ 已同步 → {out}")
    return 0


def _unique_backup_path(out: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S_%f")
    candidate = out.with_suffix(f".{stamp}.bak.json")
    seq = 1
    while candidate.exists():
        candidate = out.with_suffix(f".{stamp}_{seq}.bak.json")
        seq += 1
    return candidate


def _atomic_write_text(out: Path, content: str) -> None:
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=out.parent,
            prefix=f".{out.name}.",
            suffix=".tmp",
            delete=False,
        ) as f:
            tmp_path = f.name
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, out)
    except Exception:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


def main() -> int:
    ap = argparse.ArgumentParser(description="从 Gist 同步持仓清单到本地 portfolio.json")
    ap.add_argument("--gist-id", default=get_env_var("PORTFOLIO_GIST_ID"), help="GitHub Gist ID（或环境变量 PORTFOLIO_GIST_ID）")
    ap.add_argument("--gist-user", default=get_env_var("PORTFOLIO_GIST_USER"), help="GitHub 用户名（可选，raw URL 回退用）")
    ap.add_argument("--filename", default=get_env_var("PORTFOLIO_GIST_FILENAME", DEFAULT_FILENAME), help="Gist 内文件名")
    ap.add_argument("--url", default=get_env_var("PORTFOLIO_GIST_URL"), help="gist raw URL（可选，与 --gist-id 二选一）")
    ap.add_argument("--out", default=str(get_portfolio_path()), help="本地 portfolio.json 路径")
    ap.add_argument("--dry-run", action="store_true", help="只比对，不写入")
    ap.add_argument("--no-repair", action="store_true",
                    help="禁用 market 字段回填（默认会从上一版本地文件按代码唯一回填）")
    args = ap.parse_args()
    if not args.gist_id and not args.url:
        print("❌ 未指定 Gist：请传 --gist-id / --url，或在环境变量 / .env 中设置 PORTFOLIO_GIST_ID", file=sys.stderr)
        return 1
    return sync(
        args.url,
        Path(args.out).expanduser(),
        args.dry_run,
        args.no_repair,
        gist_id=args.gist_id,
        gist_user=args.gist_user,
        filename=args.filename,
    )


if __name__ == "__main__":
    raise SystemExit(main())
