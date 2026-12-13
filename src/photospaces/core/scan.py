"""Folder scanning, read-only."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from .elements import Element, make_element

TRASH_DIR_NAME = ".photospaces-trash"


def _is_hidden(entry: os.DirEntry) -> bool:
    # Dot-files are hidden by the system convention (and hold our trash);
    # everything else is shown, images or not.
    return entry.name.startswith(".")


def iter_files(root: Path) -> Iterator[tuple[Path, os.stat_result]]:
    """Yield every visible file under ``root``; unreadable folders are skipped."""
    stack = [root]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if _is_hidden(entry):
                        continue
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            yield Path(entry.path), entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
        except OSError:
            continue


def scan(root: Path, *, read_dates: bool = True) -> list[Element]:
    """List the elements of a folder tree. Never writes anything."""
    root = Path(root).resolve()
    return [
        make_element(path, root, stat=st, read_date=read_dates)
        for path, st in iter_files(root)
    ]
