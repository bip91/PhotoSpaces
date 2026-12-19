"""The checks, as the bottom bar tells them: how many, how many out of the
view; in the trash, what it holds. Checking a whole day from its card."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.ui.text import number, plural


class Checks(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        page.stateChanged.connect(self.changed)
        page.viewChanged.connect(self.changed)

    def _checked(self) -> list:
        return [p for p in self.library.selection if self.library.get(p) is not None]

    @Property(int, notify=changed)
    def count(self) -> int:
        return len(self._checked())

    @Property(str, notify=changed)
    def text(self) -> str:
        if self.page.trash_mode:
            return plural(self.library.trash_count(), "élément") + " dans la corbeille"
        n = self.count
        return f"{plural(n, 'photo')} {'cochées' if n > 1 else 'cochée'}"

    @Property(str, notify=changed)
    def outsideText(self) -> str:
        if self.page.trash_mode:
            return "Rien n'est détruit avant « Vider »."
        shown = [e.path for e in self.page.grid.elements]
        outside = self.library.selection.count_outside(shown)
        return f"dont {number(outside)} hors de cette vue" if outside else ""

    @Property(bool, notify=changed)
    def allFavorite(self) -> bool:
        checked = self._checked()
        return bool(checked) and all(self.library.is_favorite(p) for p in checked)

    @Property(int, notify=changed)
    def trashCount(self) -> int:
        return self.library.trash_count()

    @Slot(int)
    def toggleDay(self, row: int) -> None:
        paths = self.page.grid.day_paths(row)
        if all(p in self.library.selection for p in paths):
            self.page.controller.uncheck(paths)
        else:
            self.page.controller.check_all(paths)
