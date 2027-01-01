"""The back of a photo, in the themes where one turns it (presentation/backs says what is written
there): which one is turned. Python decides, the tile turns."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.presentation.backs import Backs


class BacksShown(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page, self.backs = page, Backs(page.library)
        self._turned = -1
        self._changes = page.library.engine.changes
        page.grid.written = self._is_written
        page.grid.modelReset.connect(self._back)  # Other photos: none turned.
        page.stateChanged.connect(self._said)
        page.theme.changed.connect(self._theme)

    def _element(self, i: int):
        found = self.page.grid.element(i)
        return found if found is not None and found.is_element else None

    def _is_written(self, element) -> bool:
        return self.page.theme.now.turned and self.backs.is_written(element)

    @Property(int, notify=changed)
    def turned(self) -> int:
        """The photo on its face, by its place in the grid; -1: none."""
        return self._turned

    @Slot(int)
    def turn(self, i: int) -> None:
        """Turned; on its back already, turned again."""
        self._turned = -1 if i == self._turned or self._element(i) is None else i
        self.changed.emit()

    @Slot(int, result="QStringList")
    def lines(self, i: int) -> list[str]:
        element = self._element(i)
        return self.backs.lines(element) if element is not None else []

    def _back(self) -> None:
        if self._turned >= 0:
            self._turned = -1
            self.changed.emit()

    def _theme(self) -> None:
        self._back()
        self.page.grid.marks_changed()

    def _said(self) -> None:
        """Something said of a photo: its back may be written now."""
        changes = self.page.library.engine.changes
        if self.page.theme.now.turned and changes != self._changes:
            self.page.grid.marks_changed()
        self._changes = changes
