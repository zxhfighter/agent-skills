"""Tests for atomic writes in invest_core.cache and sync_portfolio_from_gist, plus .env config precedence."""

from __future__ import annotations

import concurrent.futures
import importlib.util
import json
import pathlib
import sys

import pytest

from invest_core import cache
from invest_core.config import get_invest_data_dir, get_portfolio_path


def _load_gist_sync():
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    script_path = repo_root / "skills" / "stock-portfolio-ledger" / "scripts" / "sync_portfolio_from_gist.py"
    spec = importlib.util.spec_from_file_location("sync_portfolio_from_gist", script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_invest_data_dir_precedence(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    dotenv_dir = tmp_path / "from-dotenv"
    proc_dir = tmp_path / "from-process-env"
    env_file.write_text(f"INVEST_DATA_DIR={dotenv_dir}\n", encoding="utf-8")

    # Without process env var, reads repo .env.
    monkeypatch.delenv("INVEST_DATA_DIR", raising=False)
    assert get_invest_data_dir(env_file=env_file) == dotenv_dir
    assert get_portfolio_path(env_file=env_file) == dotenv_dir / "portfolio.json"

    # Process env var overrides .env.
    monkeypatch.setenv("INVEST_DATA_DIR", str(proc_dir))
    assert get_invest_data_dir(env_file=env_file) == proc_dir

    # Without either, falls back to default.
    monkeypatch.delenv("INVEST_DATA_DIR", raising=False)
    missing_env = tmp_path / "nonexistent.env"
    assert get_invest_data_dir(env_file=missing_env) == pathlib.Path("~/.local/share/agent-skills/invest").expanduser()


def test_cache_concurrent_same_key_writes_stay_valid_json(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cache.settings.api, "CACHE_DIR", str(tmp_path))

    def writer(idx: int) -> None:
        cache.save_json("kline", "same-key", {"idx": idx, "payload": "x" * 2048})

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(writer, range(40)))

    loaded = cache.load_json("kline", "same-key", ttl_seconds=60)
    assert isinstance(loaded, dict)
    assert "idx" in loaded and len(loaded["payload"]) == 2048
    # No stray .tmp files left behind.
    tmp_files = list((tmp_path / "kline").glob("*.tmp"))
    assert tmp_files == []


def test_gist_sync_atomic_write_and_unique_backups(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load_gist_sync()
    out = tmp_path / "portfolio.json"

    v1 = {
        "last_updated": "2026-12-01 10:00",
        "holdings": [{"证券代码": "600519", "证券名称": "贵州茅台", "持仓数量": 100, "成本价": 1500.0, "market": "CN"}],
    }
    v2 = {
        "last_updated": "2026-12-02 10:00",
        "holdings": [{"证券代码": "600519", "证券名称": "贵州茅台", "持仓数量": 200, "成本价": 1510.0, "market": "CN"}],
    }
    v3 = {
        "last_updated": "2026-12-03 10:00",
        "holdings": [{"证券代码": "600519", "证券名称": "贵州茅台", "持仓数量": 300, "成本价": 1520.0, "market": "CN"}],
    }

    out.write_text(json.dumps(v1, ensure_ascii=False), encoding="utf-8")

    # Simulate two rapid syncs in the same second -> must produce distinct backup files.
    monkeypatch.setattr(mod, "fetch_gist", lambda url: (v2, "mock"))
    assert mod.sync("http://mock", out) == 0
    monkeypatch.setattr(mod, "fetch_gist", lambda url: (v3, "mock"))
    assert mod.sync("http://mock", out) == 0

    backups = sorted(tmp_path.glob("portfolio.*.bak.json"))
    assert len(backups) == 2
    assert json.loads(out.read_text(encoding="utf-8"))["holdings"][0]["持仓数量"] == 300
    assert list(tmp_path.glob("*.tmp")) == []

    # Simulate atomic write failure -> existing portfolio.json must stay intact.
    def boom_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(mod.os, "replace", boom_replace)
    with pytest.raises(OSError):
        mod._atomic_write_text(out, "corrupted")
    assert json.loads(out.read_text(encoding="utf-8"))["holdings"][0]["持仓数量"] == 300
    assert list(tmp_path.glob("*.tmp")) == []


def test_gist_sync_requires_gist_id_or_url(tmp_path: pathlib.Path) -> None:
    mod = _load_gist_sync()
    with pytest.raises(ValueError, match="PORTFOLIO_GIST_ID"):
        mod.fetch_gist(url=None, gist_id=None)

