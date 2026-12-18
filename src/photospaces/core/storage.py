"""The POC's JSON files (collections, edits), read once for their take-up
into the universe. Nothing writes them any more: the user's work goes
through the engine. A damaged file is read from its ``.bak``.
"""

from __future__ import annotations

import json
from pathlib import Path


def backup_path(path: Path) -> Path:
    return path.with_name(path.name + ".bak")


def read_json(path: Path) -> dict | None:
    """The file's content, else its backup's; None if neither can be read."""
    for candidate in (path, backup_path(path)):
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # Missing or damaged: try the backup.
        if isinstance(data, dict):
            return data
    return None
