"""Utility functions."""

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

def find_static_dir(project_path: Path) -> Optional[str]:
    """Find the static directory in the project."""
    priority = ["dist", "build", "out", "public"]
    for d in priority:
        dir_path = project_path / d
        if dir_path.is_dir() and (dir_path / "index.html").exists():
            logger.info(f"Found static directory: {d}")
            return d
    return None
