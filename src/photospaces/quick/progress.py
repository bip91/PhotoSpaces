"""The band of a long wait (opening a folder, reading dates): shown only
when the wait lasts, so short ones don't flicker."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QTimer, Signal

PROGRESS_DELAY_MS = 300


class Progress(QObject):
    changed = Signal()

    def __init__(self, parent=None, stoppable=lambda: False) -> None:
        """``stoppable``: whether what is going on can be stopped (« Arrêter »)."""
        super().__init__(parent)
        self._stoppable = stoppable
        self._state = ("", 0, 0)
        self._shown = False
        self._timer = QTimer(self, singleShot=True, interval=PROGRESS_DELAY_MS)
        self._timer.timeout.connect(self._show)

    def set(self, text: str, done: int, total: int) -> None:
        self._state = (text, done, total)
        if not text:
            self._timer.stop()
            self._shown = False
        elif not self._shown and not self._timer.isActive():
            self._timer.start()
        self.changed.emit()

    def _show(self) -> None:
        self._shown = bool(self._state[0])
        self.changed.emit()

    @Property(bool, notify=changed)
    def shown(self) -> bool:
        return self._shown

    @Property(bool, notify=changed)
    def stoppable(self) -> bool:
        return self._stoppable()

    @Property(str, notify=changed)
    def text(self) -> str:
        return self._state[0]

    @Property(float, notify=changed)
    def value(self) -> float:
        """0 to 1; -1 when the length is not known."""
        _, done, total = self._state
        return min(done / total, 1.0) if total > 0 else -1.0
