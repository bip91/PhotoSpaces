"""Fast path tests for loops over every element.

``Path.is_relative_to`` builds many objects: over 10 000 elements it costs
seconds. These compare strings, with the system's case rule.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path


def within(folder: Path) -> Callable[[Path], bool]:
    """A test « is this path the folder or inside it? », made once per folder."""
    base = os.path.normcase(str(folder))
    prefix = base if base.endswith(os.sep) else base + os.sep

    def test(path: Path) -> bool:
        text = os.path.normcase(str(path))
        return text == base or text.startswith(prefix)

    return test


def folder_within(folder: Path) -> Callable[[str], bool]:
    """The same test on a folder's text (``Element.folder_text``, worked out
    once): is an element in ``folder`` or below? No path to make text of
    again for each element (perf review, 2026-12-19)."""
    base = os.path.normcase(str(folder))
    prefix = base if base.endswith(os.sep) else base + os.sep
    if os.path.normcase("A") == "A":  # Case counts (not Windows): plain strings.
        return lambda text: text == base or text.startswith(prefix)

    def test(text: str) -> bool:
        text = os.path.normcase(text)
        return text == base or text.startswith(prefix)
    return test


def is_within(path: Path, folder: Path) -> bool:
    return within(folder)(path)


def relative_to(folder: Path) -> Callable[[Path], str | None]:
    """« Where is this path inside the folder? », as a POSIX relative path
    (the form a volume stores), or None outside it. Made once per folder."""
    inside = within(folder)
    prefix_length = len(str(folder).rstrip(os.sep)) + 1

    def relative(path: Path) -> str | None:
        if not inside(path):
            return None
        return str(path)[prefix_length:].replace(os.sep, "/")

    return relative
