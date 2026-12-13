"""Unit tests for scripts/sync_links.py."""

from __future__ import annotations

import importlib.util
import os
import pathlib
import sys


def _load_sync_links():
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    script_path = repo_root / "scripts" / "sync_links.py"
    spec = importlib.util.spec_from_file_location("sync_links", script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _make_skill(base: pathlib.Path, name: str) -> pathlib.Path:
    skill_dir = base / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(f"---\nname: {name}\ndescription: test\n---\n", encoding="utf-8")
    return skill_dir


def test_preserves_third_party_symlink_conflict(tmp_path: pathlib.Path) -> None:
    mod = _load_sync_links()
    repo = tmp_path / "agent-skills"
    _make_skill(repo / "skills", "alpha")
    _make_skill(repo / "skills", "beta")

    # Adjacent directory with prefix collision ("agent-skills-thirdparty") must NOT be treated as managed.
    third_party_repo = tmp_path / "agent-skills-thirdparty"
    ext_alpha = _make_skill(third_party_repo / "skills", "alpha")
    ext_other = _make_skill(third_party_repo / "skills", "external-only")

    target_dir = tmp_path / "host-skills"
    target_dir.mkdir()
    (target_dir / "alpha").symlink_to(ext_alpha)
    (target_dir / "external-only").symlink_to(ext_other)

    counts = mod.sync_target(repo, target_dir, dry_run=False)
    assert counts["created"] == 1  # beta
    assert counts["conflicts"] == 1  # alpha
    assert counts["removed"] == 0
    assert (target_dir / "alpha").resolve() == ext_alpha.resolve()
    assert (target_dir / "external-only").resolve() == ext_other.resolve()
    assert (target_dir / "beta").resolve() == (repo / "skills" / "beta").resolve()

    # With --force, conflicting third-party symlink is replaced; unrelated external-only remains untouched.
    counts_force = mod.sync_target(repo, target_dir, dry_run=False, force=True)
    assert counts_force["updated"] == 1
    assert counts_force["kept"] == 1
    assert counts_force["conflicts"] == 0
    assert (target_dir / "alpha").resolve() == (repo / "skills" / "alpha").resolve()
    assert (target_dir / "external-only").resolve() == ext_other.resolve()


def test_handles_relative_broken_and_explicit_legacy_root_symlinks(tmp_path: pathlib.Path) -> None:
    mod = _load_sync_links()
    repo = tmp_path / "agent-skills"
    alpha_src = _make_skill(repo / "skills", "alpha")
    beta_src = _make_skill(repo / "skills", "beta")

    legacy_repo = tmp_path / "ali-openclaw"
    unrelated_same_name = tmp_path / "thirdparty" / "ali-openclaw"
    unrelated_beta = _make_skill(unrelated_same_name / "skills", "unrelated-keep")

    target_dir = tmp_path / "host-skills"
    target_dir.mkdir()

    # 1. Relative symlink pointing to our skill -> should be kept as-is.
    rel_alpha = os.path.relpath(alpha_src, target_dir)
    (target_dir / "alpha").symlink_to(rel_alpha)

    # 2. Broken/stale symlink pointing to deleted skill inside our repo -> should be removed.
    (target_dir / "deleted-skill").symlink_to(repo / "skills" / "deleted-skill")

    # 3. Legacy link inside explicit legacy_repo for deleted skill -> should be removed when legacy_roots is passed.
    (target_dir / "old-only").symlink_to(legacy_repo / "skills" / "old-only")

    # 4. Legacy link inside explicit legacy_repo for migrated skill -> should be relinked when legacy_roots is passed.
    (target_dir / "beta").symlink_to(legacy_repo / "skills" / "beta")

    # 5. Unrelated third-party checkout that happens to contain a directory named 'ali-openclaw' -> MUST stay untouched!
    (target_dir / "unrelated-keep").symlink_to(unrelated_beta)

    # Without --legacy-root, legacy_repo/beta is treated as a conflict and old-only is NOT touched.
    no_legacy_counts = mod.sync_target(repo, target_dir, dry_run=True)
    assert no_legacy_counts == {"created": 0, "updated": 0, "kept": 1, "removed": 1, "conflicts": 1}

    # With explicit legacy_roots=[legacy_repo], dry-run previews exact migration while keeping unrelated-keep.
    dry_counts = mod.sync_target(repo, target_dir, dry_run=True, legacy_roots=[legacy_repo])
    assert dry_counts == {"created": 0, "updated": 1, "kept": 1, "removed": 2, "conflicts": 0}
    assert (target_dir / "deleted-skill").is_symlink()
    assert (target_dir / "old-only").is_symlink()

    # Real run applies exact same plan.
    real_counts = mod.sync_target(repo, target_dir, dry_run=False, legacy_roots=[legacy_repo])
    assert real_counts == dry_counts
    assert not (target_dir / "deleted-skill").exists() and not (target_dir / "deleted-skill").is_symlink()
    assert not (target_dir / "old-only").exists() and not (target_dir / "old-only").is_symlink()
    assert (target_dir / "beta").resolve() == beta_src.resolve()
    assert (target_dir / "unrelated-keep").resolve() == unrelated_beta.resolve()

    # Second run is completely idempotent.
    second_counts = mod.sync_target(repo, target_dir, dry_run=False, legacy_roots=[legacy_repo])
    assert second_counts == {"created": 0, "updated": 0, "kept": 2, "removed": 0, "conflicts": 0}


def test_never_overwrites_real_directory_even_with_force(tmp_path: pathlib.Path) -> None:
    mod = _load_sync_links()
    repo = tmp_path / "agent-skills"
    _make_skill(repo / "skills", "alpha")

    target_dir = tmp_path / "host-skills"
    real_dir = target_dir / "alpha"
    real_dir.mkdir(parents=True)
    (real_dir / "sentinel.txt").write_text("keep", encoding="utf-8")

    counts = mod.sync_target(repo, target_dir, dry_run=False, force=True)
    assert counts["conflicts"] == 1
    assert not real_dir.is_symlink()
    assert (real_dir / "sentinel.txt").read_text(encoding="utf-8") == "keep"
