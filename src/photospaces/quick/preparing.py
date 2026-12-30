"""What takes long the first time (« Étiquettes »: thousands of faces sorted
out, what thousands of photos may show), worked out ahead while the person
looks at the photos: a little at a time, and never while the grid scrolls.
Asked before it is ready, a view does the rest at once (core/ahead)."""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

WORK_S = 0.008  # So long at a time: half a frame.
EVERY_MS = 25
QUIET_MS = 700  # After a gesture, an analysis, the grid scrolling.


class Preparing(QObject):
    """``works``: what can be prepared (``behind(library)``, ``prepare(library, seconds)``)."""

    ready = Signal()  # Something shown meanwhile without it can be shown again.

    def __init__(self, library, works, busy, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.library, self.works, self.busy = library, list(works), busy
        self._work = None
        self._quiet = QTimer(self, singleShot=True, interval=QUIET_MS)
        self._quiet.timeout.connect(self._begin)
        self._tick = QTimer(self, interval=EVERY_MS)
        self._tick.timeout.connect(self._go_on)

    def soon(self) -> None:
        """Once quiet: something changed, or the person is doing something."""
        self._tick.stop()
        self._quiet.start()

    def _begin(self) -> None:
        """What is behind, if anything; an analysis going on would change it at each batch."""
        self._work = None if self.busy() else next((w for w in self.works if w.behind(self.library)), None)
        if self._work is not None:
            self._tick.start()

    def _go_on(self) -> None:
        if self._work.prepare(self.library, WORK_S):
            self._tick.stop()
            self.ready.emit()
            self._quiet.start()  # The next one.

    def stop(self) -> None:
        self._quiet.stop()
        self._tick.stop()
