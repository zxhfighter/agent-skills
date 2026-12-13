"""Unit tests for scripts/_frontmatter.py, validate_skills.py, and sync_codex_policy.py."""

from __future__ import annotations

import pathlib
import subprocess
import sys

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from _frontmatter import is_explicit_only, parse_frontmatter  # noqa: E402
from sync_codex_policy import sync_codex_policies  # noqa: E402
from validate_skills import validate_repo  # noqa: E402


def _write_skill(repo: pathlib.Path, dirname: str, fm_yaml: str) -> pathlib.Path:
    d = repo / "skills" / dirname
    d.mkdir(parents=True, exist_ok=True)
    md = d / "SKILL.md"
    md.write_text(f"---\n{fm_yaml.strip()}\n---\n\n# {dirname}\n", encoding="utf-8")
    return md


def test_validate_rejects_empty_folded_description_and_name_mismatch(tmp_path: pathlib.Path) -> None:
    _write_skill(
        tmp_path,
        "bad-desc",
        """
name: bad-desc
description: >
""",
    )
    _write_skill(
        tmp_path,
        "wrong-name",
        """
name: other-name
description: valid description
disable-model-invocation: "true"
""",
    )

    errors, count, _ = validate_repo(tmp_path, check_codex_policy=False)
    assert count == 2
    assert any("bad-desc" in e and "description" in e for e in errors)
    assert any("wrong-name" in e and "does not match directory" in e for e in errors)
    assert any("wrong-name" in e and "boolean" in e for e in errors)


def test_validate_ignores_gitignored_node_modules_but_catches_tracked_forbidden(tmp_path: pathlib.Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text("**/node_modules/\n", encoding="utf-8")

    _write_skill(
        tmp_path,
        "web-demo",
        """
name: web-demo
description: demo web skill
""",
    )
    # Local gitignored node_modules should NOT fail validation.
    nm = tmp_path / "skills" / "web-demo" / "node_modules" / "pkg"
    nm.mkdir(parents=True)
    (nm / "index.js").write_text("module.exports = 1;\n", encoding="utf-8")

    errors, count, _ = validate_repo(tmp_path, check_codex_policy=False)
    assert count == 1
    assert errors == []

    # Unignored tmp-eval-output file MUST fail validation.
    bad_dir = tmp_path / "skills" / "web-demo" / "tmp-eval-output"
    bad_dir.mkdir(parents=True)
    (bad_dir / "sample.mp3").write_bytes(b"fake")

    errors2, _, _ = validate_repo(tmp_path, check_codex_policy=False)
    assert any("tmp-eval-output" in e for e in errors2)


def test_validate_scans_chinese_filenames_and_catches_tracked_root_dotenv(tmp_path: pathlib.Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text(".env\n!.env.example\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text("INVEST_DATA_DIR=~/.local/share/agent-skills/invest\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", ".env.example"], check=True)

    _write_skill(
        tmp_path,
        "cn-doc",
        """
name: cn-doc
description: skill with Chinese resource filename
""",
    )
    # Valid .env.example passes; Chinese resource file with legacy path MUST be scanned (not skipped by git quoting).
    cn_ref = tmp_path / "skills" / "cn-doc" / "参考说明.md"
    cn_ref.write_text("旧路径 ~/.hermes/skills/old\n", encoding="utf-8")

    errors, count, _ = validate_repo(tmp_path, check_codex_policy=False)
    assert count == 1
    assert any("参考说明.md" in e and "Legacy path" in e for e in errors)
    assert not any(".env.example" in e for e in errors)

    # Force-staged root .env MUST be caught by repo-wide secret scan.
    cn_ref.write_text("clean content\n", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=123\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-f", ".env"], check=True)

    errors_env, _, _ = validate_repo(tmp_path, check_codex_policy=False)
    assert any("Forbidden tracked secret/session file: .env" in e for e in errors_env)


def test_sync_codex_policy_preserves_custom_keys_in_openai_yaml(tmp_path: pathlib.Path) -> None:
    md = _write_skill(
        tmp_path,
        "demo-skill",
        """
name: demo-skill
description: explicit skill
disable-model-invocation: true
""",
    )
    assert is_explicit_only(md)
    assert parse_frontmatter(md)["name"] == "demo-skill"

    # Pre-populate custom interface metadata in agents/openai.yaml
    openai_yaml = tmp_path / "skills" / "demo-skill" / "agents" / "openai.yaml"
    openai_yaml.parent.mkdir(parents=True, exist_ok=True)
    openai_yaml.write_text(
        yaml.safe_dump({"interface": {"display_name": "Demo Skill", "short_description": "Custom"}}, sort_keys=False),
        encoding="utf-8",
    )

    code, stale, count = sync_codex_policies(tmp_path, check=True)
    assert code == 1 and stale == [openai_yaml] and count == 1

    code, _, _ = sync_codex_policies(tmp_path, check=False)
    assert code == 0

    data = yaml.safe_load(openai_yaml.read_text(encoding="utf-8"))
    assert data["interface"]["display_name"] == "Demo Skill"
    assert data["policy"]["allow_implicit_invocation"] is False

    # Re-check passes.
    code, stale, _ = sync_codex_policies(tmp_path, check=True)
    assert code == 0 and stale == []

    # Toggle back to auto-trigger: custom interface key must be preserved while policy flag is removed!
    _write_skill(
        tmp_path,
        "demo-skill",
        """
name: demo-skill
description: now auto-trigger
""",
    )
    sync_codex_policies(tmp_path, check=False)
    data_after = yaml.safe_load(openai_yaml.read_text(encoding="utf-8"))
    assert data_after["interface"]["display_name"] == "Demo Skill"
    assert "policy" not in data_after


def test_sync_codex_policy_preserves_custom_keys_even_when_mark_comment_kept(tmp_path: pathlib.Path) -> None:
    from sync_codex_policy import MARK

    _write_skill(
        tmp_path,
        "marked-skill",
        """
name: marked-skill
description: explicit skill
disable-model-invocation: true
""",
    )
    sync_codex_policies(tmp_path, check=False)
    openai_yaml = tmp_path / "skills" / "marked-skill" / "agents" / "openai.yaml"
    assert openai_yaml.read_text(encoding="utf-8").startswith(MARK)

    # User appends custom interface metadata while leaving the generated MARK comment at top.
    openai_yaml.write_text(
        openai_yaml.read_text(encoding="utf-8") + "interface:\n  display_name: Marked Custom\n",
        encoding="utf-8",
    )

    # Toggle back to auto-trigger -> must NOT delete file; must preserve interface and drop policy.
    _write_skill(
        tmp_path,
        "marked-skill",
        """
name: marked-skill
description: now auto-trigger
""",
    )
    sync_codex_policies(tmp_path, check=False)
    assert openai_yaml.is_file()
    data = yaml.safe_load(openai_yaml.read_text(encoding="utf-8"))
    assert data == {"interface": {"display_name": "Marked Custom"}}

