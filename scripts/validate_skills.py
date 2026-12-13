#!/usr/bin/env python3
"""Validate skills repository health (YAML frontmatter, clean boundaries, no leaked artifacts/paths).

Usage:
  uv run python scripts/validate_skills.py
"""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _frontmatter import FrontmatterError, parse_frontmatter  # noqa: E402
from sync_codex_policy import sync_codex_policies  # noqa: E402

FORBIDDEN_DIR_NAMES = {".venv", "node_modules", "output", "outputs", "tmp", "tmp-eval-output"}
FORBIDDEN_FILE_SUFFIXES = {".session", ".session-journal"}
FORBIDDEN_PATH_PATTERNS = [
    re.compile(r"workspace-investor"),
    re.compile(r"workspace-coder"),
    re.compile(r"ali-openclaw"),
    re.compile(r"/Users/bytedance/"),
    re.compile(r"personal/agent-skills"),
    re.compile(r"~/\.hermes/"),
]
TEXT_SCAN_SUFFIXES = {".py", ".md", ".ts", ".js", ".mjs", ".json", ".sh"}


def _iter_repo_files(repo_root: pathlib.Path, entry: pathlib.Path) -> list[pathlib.Path]:
    """List tracked + unignored files under `entry` via git so local ignored dev deps (e.g. node_modules) are skipped."""
    rel = entry.relative_to(repo_root)
    if (repo_root / ".git").exists():
        res = subprocess.run(
            ["git", "-C", str(repo_root), "ls-files", "--cached", "--others", "--exclude-standard", "--", str(rel)],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            files = []
            for line in res.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                p = repo_root / line
                if p.exists() and p.is_file():
                    files.append(p)
            return files

    # Fallback outside a git worktree: scan everything directly.
    return [p for p in entry.rglob("*") if p.is_file()]


def validate_repo(repo_root: pathlib.Path, *, check_codex_policy: bool = True) -> tuple[list[str], int, int]:
    """Validate all skills under `repo_root/skills`.

    Returns (errors, skill_count, explicit_count).
    """
    skills_dir = repo_root / "skills"
    errors: list[str] = []
    seen_names: dict[str, str] = {}
    skill_count = 0
    explicit_count = 0

    if not skills_dir.is_dir():
        return [f"skills/ directory not found at {skills_dir}"], 0, 0

    for entry in sorted(skills_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        skill_count += 1
        md = entry / "SKILL.md"
        if not md.is_file():
            errors.append(f"[{entry.name}] Missing SKILL.md")
            continue

        try:
            fm = parse_frontmatter(md)
        except FrontmatterError as exc:
            errors.append(f"[{entry.name}] {exc} in SKILL.md")
        else:
            name = fm.get("name")
            desc = fm.get("description")
            dmi = fm.get("disable-model-invocation")

            if not isinstance(name, str) or not name.strip():
                errors.append(f"[{entry.name}] Frontmatter missing non-empty string 'name'")
            else:
                name_clean = name.strip()
                if name_clean != entry.name:
                    errors.append(
                        f"[{entry.name}] Frontmatter name '{name_clean}' does not match directory '{entry.name}'"
                    )
                if name_clean in seen_names:
                    errors.append(
                        f"[{entry.name}] Duplicate skill name '{name_clean}' (also in {seen_names[name_clean]})"
                    )
                else:
                    seen_names[name_clean] = entry.name

            if not isinstance(desc, str) or not desc.strip():
                errors.append(f"[{entry.name}] Frontmatter missing non-empty string 'description'")

            if dmi is not None:
                if not isinstance(dmi, bool):
                    errors.append(
                        f"[{entry.name}] Frontmatter 'disable-model-invocation' must be a boolean, got {type(dmi).__name__}"
                    )
                elif dmi is True:
                    explicit_count += 1

        # Scan tracked + unignored files for forbidden dirs, session files, and legacy paths
        reported_forbidden_dirs: set[pathlib.Path] = set()
        for p in _iter_repo_files(repo_root, entry):
            rel_parts = p.relative_to(entry).parts
            for idx, part in enumerate(rel_parts[:-1]):
                if part in FORBIDDEN_DIR_NAMES:
                    bad_dir = entry.joinpath(*rel_parts[: idx + 1])
                    if bad_dir not in reported_forbidden_dirs:
                        reported_forbidden_dirs.add(bad_dir)
                        errors.append(
                            f"[{entry.name}] Forbidden tracked/unignored directory: {bad_dir.relative_to(repo_root)}"
                        )
                    break

            if p.suffix in FORBIDDEN_FILE_SUFFIXES:
                errors.append(f"[{entry.name}] Forbidden session file: {p.relative_to(repo_root)}")
            elif p.suffix in TEXT_SCAN_SUFFIXES:
                content = p.read_text(encoding="utf-8", errors="ignore")
                for pat in FORBIDDEN_PATH_PATTERNS:
                    if pat.search(content):
                        errors.append(
                            f"[{entry.name}] Legacy path reference '{pat.pattern}' in {p.relative_to(repo_root)}"
                        )

    if check_codex_policy:
        code, stale, _ = sync_codex_policies(repo_root, check=True)
        if code != 0:
            stale_list = ", ".join(str(p.relative_to(repo_root)) for p in stale)
            errors.append(
                f"Codex policy drift detected ({stale_list}). Run: uv run python scripts/sync_codex_policy.py"
            )

    return errors, skill_count, explicit_count


def main() -> int:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    errors, skill_count, explicit_count = validate_repo(repo_root, check_codex_policy=True)

    if errors:
        print(f"FAILED with {len(errors)} error(s):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"OK: validated {skill_count} skills "
        f"({skill_count - explicit_count} auto-trigger, {explicit_count} explicit-only)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
