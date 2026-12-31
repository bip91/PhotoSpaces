"""A page over the main one, in its shape: a column on the left, a search above, what is
said in the middle, « Que faire ? » still below (« Réglages », « Aide »). Drawn by SidePage.qml."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot


class SidePage(QObject):
    changed = Signal()
    shownChanged = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._text = ""
        self._shown = False
        self._content: list[dict] = []

    # -- open, closed ---------------------------------------------------------------------

    shown = Property(bool, lambda self: self._shown, notify=shownChanged)

    @Slot()
    @Slot(str)
    def open(self, key: str = "") -> None:
        """At ``key``, or as it was left; one such page at a time."""
        for other in self.page.sides:
            if other is not self and other.shown:
                other.close()
        self.go(key)
        self._text = ""
        self._show(True)

    @Slot()
    def close(self) -> None:
        self._show(False)

    def _show(self, shown: bool) -> None:
        self._shown = shown
        self.shownChanged.emit()
        self.page.suggestions.hide()
        self.page.asideChanged.emit()
        self.page.actions.refresh()
        self.refresh()

    # -- the column, as the page's own (ViewLine.qml) ---------------------------------------

    lines = Property("QVariantList", lambda self: self.column(), notify=changed)
    currentKey = Property(str, lambda self: "" if self._text else self.current(), notify=changed)

    @Slot(str)
    def choose(self, key: str) -> None:
        self.go(key)
        self._text = ""
        self.refresh()

    # -- the search ---------------------------------------------------------------------------

    text = Property(str, lambda self: self._text, notify=changed)
    content = Property("QVariantList", lambda self: self._content, notify=changed)  # What is in the middle.
    title = Property(str, lambda self: self.heading(), notify=changed)

    @Slot(str)
    def search(self, text: str) -> None:
        self._text = text if text.strip() else ""
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        if self._shown:
            self._content = self.middle()
            self.changed.emit()

    # -- what each says of its own ---------------------------------------------------------------

    def go(self, key: str) -> None:
        """To this line of the column; one it does not have: where it is."""
        raise NotImplementedError

    def column(self) -> list[dict]:
        raise NotImplementedError

    def current(self) -> str:
        raise NotImplementedError

    def heading(self) -> str:
        raise NotImplementedError

    def middle(self) -> list[dict]:
        """What is shown in the middle, worked out again."""
        raise NotImplementedError


__all__ = ["SidePage"]
