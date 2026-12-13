#!/usr/bin/env python3
"""Declaratively link skills from this repository into Agent client skill directories.

Supports Antigravity (~/.gemini/config/skills), Claude Code (~/.claude/skills),
Codex (~/.codex/skills), and Cursor (~/.cursor/skills).

Safely removes stale symlinks pointing into this repo (or legacy `ali-openclaw`
paths), while leaving unrelated third-party skills untouched unless `--force` is
explicitly passed for conflicting symlinks.

Usage:
  uv run python scripts/sync_links.py --target gemini --dry-run
  uv run python scripts/sync_links.py --target gemini
  uv run python scripts/sync_links.py --target all
"""

from __future__ import annotations

import argparse
import dataclasses
import os
import pathlib
from typing import Literal

TARGETS: dict[str, pathlib.Path] = {
    "gemini": pathlib.Path.home() / ".gemini" / "config" / "skills",
    "claude": pathlib.Path.home() / ".claude" / "skills",
    "codex": pathlib.Path.home() / ".codex" / "skills",
    "cursor": pathlib.Path.home() / ".cursor" / "skills",
}

ActionKind = Literal["mkdir", "link", "update", "keep", "remove", "conflict"]


@dataclasses.dataclass(frozen=True)
class SyncAction:
    kind: ActionKind
    name: str
    dst: pathlib.Path
    src: pathlib.Path | None = None
    existing_target: pathlib.Path | None = None
    reason: str | None = None


def resolve_symlink_target(link_path: pathlib.Path) -> pathlib.Path:
    """Resolve a symlink's target relative to its parent directory (works for broken links too)."""
    raw = os.readlink(link_path)
    raw_path = pathlib.Path(raw)
    if raw_path.is_absolute():
        return raw_path.resolve(strict=False)
    return (link_path.parent.resolve(strict=False) / raw_path).resolve(strict=False)


def is_managed_by_repo(resolved_target: pathlib.Path, skills_root: pathlib.Path) -> bool:
    """Return True if resolved_target is inside this repo's skills/ directory."""
    try:
        resolved_target.relative_to(skills_root)
        return True
    except ValueError:
        return False


def is_under_legacy_roots(resolved_target: pathlib.Path, legacy_roots: list[pathlib.Path]) -> bool:
    """Return True iff resolved_target is inside one of the explicitly provided legacy repo roots."""
    for root in legacy_roots:
        try:
            resolved_target.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def discover_skills(repo_root: pathlib.Path) -> dict[str, pathlib.Path]:
    skills_root = (repo_root / "skills").resolve()
    return {
        d.name: d.resolve()
        for d in sorted(skills_root.iterdir())
        if d.is_dir() and (d / "SKILL.md").is_file()
    }


def plan_sync(
    repo_root: pathlib.Path,
    target_dir: pathlib.Path,
    *,
    legacy_roots: list[pathlib.Path] | None = None,
    force: bool = False,
) -> list[SyncAction]:
    """Build a deterministic sync plan shared by dry-run and real execution."""
    repo_root = repo_root.resolve()
    skills_root = (repo_root / "skills").resolve()
    resolved_legacy_roots = [p.expanduser().resolve(strict=False) for p in (legacy_roots or [])]
    desired = discover_skills(repo_root)
    actions: list[SyncAction] = []

    if not target_dir.exists():
        actions.append(SyncAction(kind="mkdir", name=target_dir.name, dst=target_dir))
    else:
        for item in sorted(target_dir.iterdir()):
            if not item.is_symlink():
                continue
            if item.name in desired:
                # Handled in the desired-skills loop below so every entry produces exactly one action.
                continue
            resolved_target = resolve_symlink_target(item)
            if is_managed_by_repo(resolved_target, skills_root):
                actions.append(
                    SyncAction(
                        kind="remove",
                        name=item.name,
                        dst=item,
                        existing_target=resolved_target,
                        reason="stale link from this repo",
                    )
                )
            elif resolved_legacy_roots and is_under_legacy_roots(resolved_target, resolved_legacy_roots):
                actions.append(
                    SyncAction(
                        kind="remove",
                        name=item.name,
                        dst=item,
                        existing_target=resolved_target,
                        reason="legacy repo link",
                    )
                )

    for name, src in desired.items():
        dst = target_dir / name
        if dst.is_symlink():
            resolved_target = resolve_symlink_target(dst)
            if resolved_target == src:
                actions.append(
                    SyncAction(kind="keep", name=name, dst=dst, src=src, existing_target=resolved_target)
                )
                continue

            managed = is_managed_by_repo(resolved_target, skills_root)
            legacy = bool(resolved_legacy_roots) and is_under_legacy_roots(resolved_target, resolved_legacy_roots)
            if managed or legacy or force:
                reason = (
                    "relink legacy repo"
                    if legacy
                    else "update managed link"
                    if managed
                    else "forced overwrite of third-party symlink"
                )
                actions.append(
                    SyncAction(
                        kind="update",
                        name=name,
                        dst=dst,
                        src=src,
                        existing_target=resolved_target,
                        reason=reason,
                    )
                )
            else:
                actions.append(
                    SyncAction(
                        kind="conflict",
                        name=name,
                        dst=dst,
                        src=src,
                        existing_target=resolved_target,
                        reason="third-party symlink (pass --force to replace)",
                    )
                )
        elif dst.exists():
            actions.append(
                SyncAction(
                    kind="conflict",
                    name=name,
                    dst=dst,
                    src=src,
                    reason="non-symlink directory/file exists",
                )
            )
        else:
            actions.append(SyncAction(kind="link", name=name, dst=dst, src=src))

    return actions


def apply_plan(
    target_dir: pathlib.Path,
    actions: list[SyncAction],
    *,
    dry_run: bool = False,
) -> dict[str, int]:
    """Execute or preview a sync plan and return action counts."""
    counts = {"created": 0, "updated": 0, "kept": 0, "removed": 0, "conflicts": 0}
    prefix = "[DRY-RUN] " if dry_run else ""

    for act in actions:
        if act.kind == "mkdir":
            print(f"{prefix}mkdir -p {act.dst}")
            if not dry_run:
                act.dst.mkdir(parents=True, exist_ok=True)
        elif act.kind == "remove":
            print(f"{prefix}REMOVE {act.name} -> {act.existing_target} ({act.reason})")
            if not dry_run:
                act.dst.unlink()
            counts["removed"] += 1
        elif act.kind == "link":
            assert act.src is not None
            print(f"{prefix}LINK {act.name} -> {act.src}")
            if not dry_run:
                act.dst.symlink_to(act.src)
            counts["created"] += 1
        elif act.kind == "update":
            assert act.src is not None
            print(f"{prefix}UPDATE {act.name}: {act.existing_target} -> {act.src} ({act.reason})")
            if not dry_run:
                act.dst.unlink()
                act.dst.symlink_to(act.src)
            counts["updated"] += 1
        elif act.kind == "keep":
            counts["kept"] += 1
        elif act.kind == "conflict":
            target_info = f" -> {act.existing_target}" if act.existing_target else ""
            print(f"[CONFLICT] Skipping {act.dst}{target_info} ({act.reason})")
            counts["conflicts"] += 1

    mode = "DRY-RUN" if dry_run else "DONE"
    print(
        f"[{mode}] {target_dir}: "
        f"created={counts['created']}, updated={counts['updated']}, "
        f"kept={counts['kept']}, removed={counts['removed']}, conflicts={counts['conflicts']}"
    )
    return counts


def sync_target(
    repo_root: pathlib.Path,
    target_dir: pathlib.Path,
    *,
    dry_run: bool = False,
    legacy_roots: list[pathlib.Path] | None = None,
    force: bool = False,
) -> dict[str, int]:
    actions = plan_sync(
        repo_root,
        target_dir,
        legacy_roots=legacy_roots,
        force=force,
    )
    return apply_plan(target_dir, actions, dry_run=dry_run)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync agent-skills symlinks to client directories")
    parser.add_argument(
        "--target",
        choices=["gemini", "claude", "codex", "cursor", "all"],
        default="gemini",
    )
    parser.add_argument(
        "--target-dir",
        type=pathlib.Path,
        default=None,
        help="Override destination directory (useful for testing or custom host paths)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying filesystem")
    parser.add_argument(
        "--legacy-root",
        dest="legacy_roots",
        action="append",
        type=pathlib.Path,
        default=[],
        help="Explicit legacy repository root whose symlinks may be pruned or relinked (repeatable)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite conflicting third-party symlinks (non-symlink files/dirs are still skipped)",
    )
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(__file__).resolve().parent.parent
    if args.target_dir is not None:
        sync_target(
            repo_root,
            args.target_dir.expanduser(),
            dry_run=args.dry_run,
            legacy_roots=args.legacy_roots,
            force=args.force,
        )
        return 0

    selected = list(TARGETS.keys()) if args.target == "all" else [args.target]
    for key in selected:
        sync_target(
            repo_root,
            TARGETS[key],
            dry_run=args.dry_run,
            legacy_roots=args.legacy_roots,
            force=args.force,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
