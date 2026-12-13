#!/usr/bin/env python3
"""把本地 portfolio.json 写回 GitHub Gist（持仓清单唯一真实来源）。

前置：`gh` CLI 已登录且具备 gist 权限（`gh auth status` 的 scopes 里要有 gist）。
      用 `gh api` 走 PATCH /gists/{id}，不碰任何明文 token。

安全设计（防止覆盖你手工维护的内容）：
  1. 默认 dry-run，只有显式 --push 才写。
  2. 写前先把远端现状快照到 <out>.remote.<时间戳>.json，随时可回滚。
  3. 乐观并发：若远端 last_updated 比本地新 → 说明 gist 在我们读取后被改过，拒绝写入（--force 跳过）。
  4. 写后回读校验：重新拉取远端，确认内容与本地一致才算成功。

用法：
    python3 sync_portfolio_to_gist.py --gist-id <gist_id>                 # 只比对，不写
    python3 sync_portfolio_to_gist.py --gist-id <gist_id> --push          # 写回
    python3 sync_portfolio_to_gist.py --gist-id <gist_id> --push --force  # 忽略并发保护

也可通过环境变量或仓库根 `.env` 提供默认参数：
    PORTFOLIO_GIST_ID=<your-gist-id>
    PORTFOLIO_GIST_FILENAME=portfolio.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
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


def gh(*args: str) -> tuple[int, str, str]:
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def fetch_remote(gist_id: str, filename: str = DEFAULT_FILENAME) -> dict | None:
    rc, out, err = gh("api", f"gists/{gist_id}")
    if rc != 0:
        print(f"❌ 读取远端失败：{err.strip()[:200]}", file=sys.stderr)
        return None
    node = json.loads(out)
    f = node.get("files", {}).get(filename)
    if not f:
        print(f"❌ 远端 gist 里没有 {filename}", file=sys.stderr)
        return None
    if f.get("truncated"):
        rc2, out2, _ = gh("api", f["raw_url"])
        return json.loads(out2)
    return json.loads(f["content"])


def summarize(d: dict) -> str:
    from collections import Counter
    c = Counter(h.get("market") for h in d.get("holdings", []))
    order = ["CN", "HK", "US", "FUND"]
    parts = [f"{m}={c.get(m,0)}" for m in order if c.get(m)]
    return f"{len(d.get('holdings',[]))} 条 [{' | '.join(parts)}] last_updated={d.get('last_updated')}"


def push(
    local_path: Path,
    push_flag: bool,
    force: bool,
    gist_id: str,
    filename: str = DEFAULT_FILENAME,
) -> int:
    if not gist_id:
        print("❌ 未指定 --gist-id（也未配置 PORTFOLIO_GIST_ID）", file=sys.stderr)
        return 1
    if not local_path.exists():
        print(f"❌ 本地文件不存在：{local_path}", file=sys.stderr)
        return 1
    local = json.loads(local_path.read_text(encoding="utf-8"))

    remote = fetch_remote(gist_id, filename=filename)
    if remote is None:
        return 1

    print(f"远端: {summarize(remote)}")
    print(f"本地: {summarize(local)}")

    if json.dumps(remote, ensure_ascii=False, sort_keys=True) == \
       json.dumps(local, ensure_ascii=False, sort_keys=True):
        print("✅ 远端与本地一致，无需写入。")
        return 0

    # 逐条差异
    rmap = {str(h.get("证券代码")): h for h in remote.get("holdings", [])}
    lmap = {str(h.get("证券代码")): h for h in local.get("holdings", [])}
    for code in sorted(set(rmap) | set(lmap)):
        r, l = rmap.get(code), lmap.get(code)
        if r is None:
            print(f"  + 本地新增: {l.get('证券名称')}({code})")
        elif l is None:
            print(f"  - 本地缺失: {r.get('证券名称')}({code}) ← 会被远端保留？否，本次为整文件覆盖")
        elif json.dumps(r, ensure_ascii=False, sort_keys=True) != \
                json.dumps(l, ensure_ascii=False, sort_keys=True):
            keys = sorted(set(r) | set(l))
            diff = {k: (r.get(k), l.get(k)) for k in keys if r.get(k) != l.get(k)}
            print(f"  ~ {l.get('证券名称')}({code}): {diff}")

    if not push_flag:
        print("🔎 dry-run：以上差异未写入。加 --push 执行。")
        return 0

    # 乐观并发保护：远端比本地新说明读取后被改过
    r_upd, l_upd = str(remote.get("last_updated") or ""), str(local.get("last_updated") or "")
    if r_upd > l_upd and not force:
        print(f"⛔ 远端 last_updated({r_upd}) 比本地({l_upd}) 新 —— gist 在你上次同步后被改过。", file=sys.stderr)
        print("   请先跑 sync_portfolio_from_gist.py 重新拉取，确认无误后再推；确要覆盖加 --force。", file=sys.stderr)
        return 1

    # 写前备份远端
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    bak = local_path.with_name(f"{local_path.stem}.remote.{stamp}.json")
    bak.write_text(json.dumps(remote, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"🗂  远端快照已存 → {bak.name}")

    payload = json.dumps(local, ensure_ascii=False, indent=2)
    rc, out, err = gh("api", "-X", "PATCH", f"gists/{gist_id}",
                      "-f", f"files[{filename}][content]={payload}")
    if rc != 0:
        print(f"❌ 写入失败：{err.strip()[:300]}", file=sys.stderr)
        return 1

    # 写后回读校验
    check = fetch_remote(gist_id, filename=filename)
    if check is None or json.dumps(check, ensure_ascii=False, sort_keys=True) != \
            json.dumps(local, ensure_ascii=False, sort_keys=True):
        print("⚠️ 写入返回成功，但回读内容与本地不一致，请人工核对！", file=sys.stderr)
        return 1
    print("✅ 已写回并回读校验通过。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="把本地 portfolio.json 写回 Gist")
    ap.add_argument("--local", default=str(get_portfolio_path()))
    ap.add_argument("--gist-id", default=get_env_var("PORTFOLIO_GIST_ID") or "", help="目标 gist id（或环境变量 PORTFOLIO_GIST_ID）")
    ap.add_argument("--filename", default=get_env_var("PORTFOLIO_GIST_FILENAME", DEFAULT_FILENAME), help="Gist 内文件名")
    ap.add_argument("--push", action="store_true", help="真正写入（默认只比对）")
    ap.add_argument("--force", action="store_true", help="忽略 last_updated 并发保护")
    args = ap.parse_args()
    return push(Path(args.local).expanduser(), args.push, args.force, args.gist_id, filename=args.filename)


if __name__ == "__main__":
    raise SystemExit(main())
