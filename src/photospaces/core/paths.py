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


def is_within(path: Path, folder: Path) -> bool:
    return within(folder)(path)
