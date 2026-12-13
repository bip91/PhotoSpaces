"""The selection: checked elements, kept across views.

The selection is an object of its own, not a state of the screen. Its keys
are element paths. Snapshots let the UI undo any change of the selection.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path


class Selection:
    def __init__(self, keys: Iterable[Path] = ()) -> None:
        self._keys: set[Path] = set(keys)

    def __contains__(self, key: object) -> bool:
        return key in self._keys

    def __len__(self) -> int:
        return len(self._keys)

    def __iter__(self) -> Iterator[Path]:
        return iter(self._keys)

    def set_checked(self, key: Path, checked: bool) -> None:
        if checked:
            self._keys.add(key)
        else:
            self._keys.discard(key)

    def toggle(self, key: Path) -> bool:
        """Flip one element; return its new state."""
        checked = key not in self._keys
        self.set_checked(key, checked)
        return checked

    def check_all(self, keys: Iterable[Path]) -> None:
        """« Tout cocher »: check every element of the current view."""
        self._keys.update(keys)

    def uncheck(self, keys: Iterable[Path]) -> None:
        self._keys.difference_update(keys)

    def invert(self, keys: Iterable[Path]) -> None:
        """« Inverser » within the current view; checks elsewhere are kept."""
        self._keys.symmetric_difference_update(set(keys))

    def clear(self) -> None:
        """« Tout décocher »: everywhere, not only in the current view."""
        self._keys.clear()

    def count_outside(self, visible: Iterable[Path]) -> int:
        """How many checked elements are not in the current view."""
        return len(self._keys - set(visible))

    def snapshot(self) -> frozenset[Path]:
        return frozenset(self._keys)

    def restore(self, snapshot: frozenset[Path]) -> None:
        self._keys = set(snapshot)
