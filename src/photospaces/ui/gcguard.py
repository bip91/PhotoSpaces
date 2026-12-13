"""Run Python's cycle collector on the main thread only.

Python starts the cycle collector in whatever thread happens to allocate.
When that is a worker thread (thumbnails, scans, dates), it may destroy Qt
objects that belong to the window while the main thread is painting: the
program crashes. So automatic collection is turned off, and a timer on the
main thread collects instead, with the same thresholds.
"""

from __future__ import annotations

import gc

from PySide6.QtCore import QObject, QTimer

INTERVAL_MS = 500
FULL_EVERY = 120  # Ticks: one full collection a minute.


class MainThreadGarbageCollector(QObject):
    def __init__(self, parent: QObject | None = None, interval_ms: int = INTERVAL_MS) -> None:
        super().__init__(parent)
        self.thresholds = gc.get_threshold()
        self._ticks = 0
        gc.disable()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(interval_ms)

    def check(self) -> None:
        """A young collection when enough objects were made (Python's own trigger);
        a full one now and then. Works whatever the collector's generations."""
        self._ticks += 1
        if self._ticks >= FULL_EVERY:
            self._ticks = 0
            gc.collect()
        elif gc.get_count()[0] > self.thresholds[0]:
            gc.collect(0)

    def stop(self) -> None:
        self.timer.stop()
        gc.enable()
