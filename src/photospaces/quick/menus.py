"""Menus built in Python: a list of lines for MenuPopup.qml, each line's
deed kept here until a click (``run``) or the next menu."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, Slot


class Menus(QObject):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._deeds: dict[int, Callable[[], None]] = {}

    def start(self) -> None:
        """A new menu: the last one's deeds are forgotten."""
        self._deeds.clear()

    def item(self, text: str, do: Callable[[], None] | None, enabled: bool = True,
             indent: bool = False, icon: str = "", tint: str = "") -> dict:
        """``icon``: drawn before the text (quick/icons.py), in ``tint`` (a colour of
        the charter) if given."""
        key = len(self._deeds) + 1
        if do is not None:
            self._deeds[key] = do
        return {"id": key, "text": text, "enabled": enabled and do is not None, "heading": False,
                "indent": indent, "icon": icon, "tint": tint}

    @staticmethod
    def heading(text: str) -> dict:
        return {"id": -1, "text": text, "enabled": False, "heading": True, "indent": False,
                "icon": "", "tint": ""}

    @Slot(int)
    def run(self, key: int) -> None:
        do = self._deeds.get(key)
        self._deeds.clear()
        if do is not None:
            do()
