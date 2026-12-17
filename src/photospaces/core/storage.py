"""JSON files of the user's own work, in the application's data folder.

Every write is atomic, and keeps the previous version as ``<name>.bak``; a
damaged file is read from its backup.
"""

from __future__ import annotations

import json
import os
import shutil
import uuid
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


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    if path.exists():
        shutil.copy2(path, backup_path(path))
    os.replace(temporary, path)
