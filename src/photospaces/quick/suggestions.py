"""The list under the search field or the action line: one list, shown for
one of them at a time; the one that filled it decides what a choice does."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core.suggest import Suggestion
from photospaces.quick import style
from photospaces.quick.text import number


class Suggestions(QObject):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.items: list = []
        self._mode = ""  # « search », « action » or nothing shown.
        self._choose: Callable[[object], str] = lambda s: ""

    def show(self, mode: str, items: list, choose: Callable[[object], str]) -> None:
        """``choose(item)`` does the choice, returns the text to leave in the field."""
        self._mode = mode if items else ""
        self.items, self._choose = items, choose
        self.changed.emit()

    @Slot()
    def hide(self) -> None:
        if self._mode:
            self._mode, self.items = "", []
            self.changed.emit()

    @Property(str, notify=changed)
    def mode(self) -> str:
        return self._mode

    @Property("QVariantList", notify=changed)
    def lines(self):
        lines = []
        for s in self.items:
            if isinstance(s, Suggestion):
                facet = s.criterion is None
                colour = style.TEXT if facet else style.FAMILY_COLOURS.get(
                    s.criterion.tag_style, ("", style.TEXT))[1]
                count = "›" if facet else (number(s.count) if s.count is not None else "")
                detail = s.detail if facet or not s.detail else f"dans {s.detail}"
                lines.append({"text": s.text, "detail": detail, "count": count, "colour": colour,
                              "bold": facet, "enabled": True})
            else:
                lines.append({"text": s.text, "detail": s.detail, "count": s.count, "colour":
                              style.TEXT if s.enabled else style.MUTED, "bold": False,
                              "enabled": s.enabled})
        return lines

    @Slot(int, result=str)
    def choose(self, i: int) -> str:
        """A line of the list chosen; returns the text to leave in the field."""
        if not 0 <= i < len(self.items):
            return ""
        return self._choose(self.items[i])
