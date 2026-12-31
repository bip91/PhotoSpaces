"""A word in passing: what was just done, with nothing to answer; it goes by itself."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QTimer, Signal

SHOWN_MS = 6000


class Notice(QObject):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._text = ""
        self._timer = QTimer(self, singleShot=True, interval=SHOWN_MS)
        self._timer.timeout.connect(lambda: self.say(""))

    def say(self, text: str) -> None:
        self._text = text
        self._timer.start() if text else self._timer.stop()
        self.changed.emit()

    @Property(str, notify=changed)
    def text(self) -> str:
        return self._text


__all__ = ["Notice"]
