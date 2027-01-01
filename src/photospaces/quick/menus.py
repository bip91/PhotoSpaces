"""Menus built in Python: a list of lines for MenuPopup.qml, each line's
deed kept here until a click (``run``) or the next menu."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from PySide6.QtCore import QObject, Slot

from photospaces.presentation.menus import Find, Menu, Open, Section
from photospaces.presentation.targets import Target


class Menus(QObject):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._deeds: dict[int, Callable[[], None]] = {}

    def start(self) -> None:
        """A new menu: the last one's deeds are forgotten."""
        self._deeds.clear()

    def item(self, text: str, do: Callable[[], None] | None, enabled: bool = True,
             indent: bool = False, icon: str = "", tint: str = "", more: bool = False) -> dict:
        """``icon``: drawn before the text (quick/icons.py), in ``tint`` (a colour of
        the charter) if given. ``more``: its deed returns another menu, shown in
        place of this one (``open``)."""
        key = len(self._deeds) + 1
        if do is not None:
            self._deeds[key] = do
        return {"id": key, "text": text, "enabled": enabled and do is not None, "heading": False,
                "indent": indent, "icon": icon, "tint": tint, "more": more, "target": False, "find": False}

    @staticmethod
    def heading(text: str) -> dict:
        return {"id": -1, "text": text, "enabled": False, "heading": True, "indent": False,
                "icon": "", "tint": "", "more": False, "target": False, "find": False}

    @classmethod
    def target(cls, text: str) -> dict:
        """The head of a menu: what its lines act on."""
        return {**cls.heading(text), "heading": False, "target": True}

    def draw(self, menu: Menu, run: Callable, back: Menu | None = None) -> list[dict]:
        """A menu of the core (presentation/menus) as lines: headed by its target, with the way
        ``back`` to the one that opened it; ``run(invocation, target)`` does an action."""
        self.start()
        head = f"{menu.target.text} · {menu.title}" if menu.title else menu.target.text
        lines = [self.target(head)]
        if menu.find is not None:
            lines.append(self.field(menu.find, run, menu.target))
        if back is not None:
            lines.append(self.item("Revenir", lambda: self.draw(back, run), more=True, icon="chevron_left"))
        return lines + self.lines(menu.sections, run, menu)

    def field(self, find: Find, run: Callable, target: Target) -> dict:
        """The field at the head of a menu: ``find(id, text)`` gives the lines to show under it."""
        there = Menu(target, ())
        line = self.item(find.prompt, lambda text: self.lines(find.found(text), run, there))
        return {**line, "find": True}

    def lines(self, sections: Iterable[Section], run: Callable, menu: Menu) -> list[dict]:
        """``menu``: where they are, for the way back and the target."""
        lines = []
        for section in sections:
            if section.title:
                lines.append(self.heading(section.title))
            for line in section.lines:
                if isinstance(line, Open):
                    lines.append(self.item(line.text, lambda o=line: self.draw(o.menu(), run, menu), more=True))
                else:
                    lines.append(self.item(
                        f"{line.text}  ({line.reason})" if line.reason else line.text,
                        None if line.invocation is None else lambda a=line: run(a.invocation, menu.target),
                        icon=line.icon, tint=line.tint))
        return lines

    @Slot(int, result="QVariantList")
    def open(self, key: int) -> list[dict]:
        """The menu a line opens (``more``)."""
        do = self._deeds.get(key)
        return do() if do is not None else []

    @Slot(int, str, result="QVariantList")
    def find(self, key: int, text: str) -> list[dict]:
        """What ``text`` finds, typed in the field ``key``."""
        do = self._deeds.get(key)
        return do(text) if do is not None else []

    @Slot(int)
    def run(self, key: int) -> None:
        do = self._deeds.get(key)
        self._deeds.clear()
        if do is not None:
            do()
