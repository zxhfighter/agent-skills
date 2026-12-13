"""Shared YAML frontmatter parser for SKILL.md files."""

from __future__ import annotations

import pathlib
import re
from typing import Any

import yaml

_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)


class FrontmatterError(ValueError):
    """Raised when a SKILL.md file has missing or malformed YAML frontmatter."""


def parse_frontmatter(md_path: pathlib.Path) -> dict[str, Any]:
    """Parse YAML frontmatter from a SKILL.md file and return a dict.

    Raises FrontmatterError if frontmatter is missing, invalid YAML, or not a mapping.
    """
    text = md_path.read_text(encoding="utf-8")
    m = _FRONTMATTER_RE.match(text)
    if not m:
        raise FrontmatterError("Missing YAML frontmatter block delimited by '---'")
    try:
        data = yaml.safe_load(m.group(1))
    except yaml.YAMLError as exc:
        raise FrontmatterError(f"Invalid YAML in frontmatter: {exc}") from exc
    if not isinstance(data, dict):
        raise FrontmatterError("YAML frontmatter must be a mapping")
    return data


def is_explicit_only(md_path: pathlib.Path) -> bool:
    """Return True iff SKILL.md frontmatter sets `disable-model-invocation: true`."""
    try:
        fm = parse_frontmatter(md_path)
    except FrontmatterError:
        return False
    return fm.get("disable-model-invocation") is True
