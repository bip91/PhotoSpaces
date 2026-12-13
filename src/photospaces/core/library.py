"""The library: opened folders, their elements, the selection and the trash."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from .elements import Element, Kind, make_element
from .scan import scan
from .selection import Selection
from .trash import Trash, TrashEntry, TrashError


@dataclass
class TrashResult:
    entries: list[TrashEntry] = field(default_factory=list)
    failed: list[tuple[Path, str]] = field(default_factory=list)


class Library:
    def __init__(self) -> None:
        self.roots: list[Path] = []
        self.selection = Selection()
        self._elements: dict[Path, Element] = {}
        self._trashes: dict[Path, Trash] = {}
        self._pending_dates: set[Path] = set()

    # -- folders ------------------------------------------------------------

    def open_folder(self, folder: Path, *, read_dates: bool = True) -> int:
        """Open a folder (read-only). Returns the number of new elements.

        With ``read_dates=False`` the folder opens at once; capture dates are
        then read in the background (``pending_dates`` / ``apply_date``).
        """
        root = Path(folder).resolve()
        if any(root.is_relative_to(r) for r in self.roots):
            return 0
        for inner in [r for r in self.roots if r.is_relative_to(root)]:
            self.close_folder(inner)
        self.roots.append(root)
        self._trashes[root] = Trash(root)
        found = scan(root, read_dates=read_dates)
        for element in found:
            self._elements[element.path] = element
            if not read_dates and element.kind is Kind.PHOTO:
                self._pending_dates.add(element.path)
        return len(found)

    def close_folder(self, root: Path) -> None:
        root = Path(root).resolve()
        self.roots.remove(root)
        del self._trashes[root]
        gone = [p for p, e in self._elements.items() if e.root == root]
        for path in gone:
            del self._elements[path]
        self._pending_dates.difference_update(gone)
        self.selection.uncheck(gone)

    def root_of(self, path: Path) -> Path | None:
        for root in self.roots:
            if Path(path).is_relative_to(root):
                return root
        return None

    # -- elements -----------------------------------------------------------

    def elements(self) -> list[Element]:
        return list(self._elements.values())

    def get(self, path: Path) -> Element | None:
        return self._elements.get(path)

    def __len__(self) -> int:
        return len(self._elements)

    def checked(self) -> list[Element]:
        return [self._elements[p] for p in self.selection if p in self._elements]

    def pending_dates(self) -> list[Path]:
        """Photos whose capture date has not been read yet."""
        return sorted(self._pending_dates)

    def apply_date(self, path: Path, taken_at: datetime | None) -> Element | None:
        """Record a capture date read in the background (by ``exif.read_capture_date``)."""
        self._pending_dates.discard(path)
        element = self._elements.get(path)
        if element is None:
            return None
        updated = replace(element, taken_at=taken_at)
        self._elements[path] = updated
        return updated

    # -- trash --------------------------------------------------------------

    def trash(self, paths: Iterable[Path]) -> TrashResult:
        """Move files to their root's trash. They leave every view but the trash,
        and the selection."""
        result = TrashResult()
        for path in paths:
            root = self.root_of(path)
            if root is None:
                result.failed.append((path, "hors des dossiers ouverts"))
                continue
            try:
                entry = self._trashes[root].put(path)
            except TrashError as error:
                result.failed.append((path, str(error)))
                continue
            self._elements.pop(entry.original, None)
            self._pending_dates.discard(entry.original)
            self.selection.set_checked(entry.original, False)
            result.entries.append(entry)
        return result

    def restore(self, entries: Iterable[TrashEntry]) -> list[Path]:
        restored = []
        for entry in entries:
            root = self.root_of(entry.original)
            if root is None:
                raise TrashError(f"{entry.original} n'est plus dans un dossier ouvert")
            path = self._trashes[root].restore(entry.id)
            self._elements[path] = make_element(path, root)
            restored.append(path)
        return restored

    def trashed(self) -> list[tuple[TrashEntry, Element]]:
        """Trash content, as elements pointing at the stored files."""
        items = []
        for root, trash in self._trashes.items():
            for entry in trash.entries():
                if entry.stored.exists():
                    element = make_element(entry.stored, root, name=entry.original.name)
                    items.append((entry, element))
        return items

    def trash_count(self) -> int:
        return sum(len(trash) for trash in self._trashes.values())

    def empty_trash(self) -> int:
        """« Vider la corbeille »: destructive. The UI must confirm first."""
        return sum(trash.empty() for trash in self._trashes.values())
