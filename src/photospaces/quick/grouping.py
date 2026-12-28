"""The faces found grouped by likeness off the main thread (core/naming.FaceIndex):
with many (18 000 take seconds), « Étiquettes » shows them at once, and their
groups when they are worked out."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from photospaces.core.naming import FaceIndex, grouped


class _Signals(QObject):
    done = Signal(int, object)


class _GroupJob(QRunnable):
    def __init__(self, generation: int, found: list) -> None:
        super().__init__()
        self.generation, self.found = generation, found
        self.signals = _Signals()

    def run(self) -> None:
        self.signals.done.emit(self.generation, grouped(self.found))


class FaceGrouping(QObject):
    """Groups the faces of ``index`` one job at a time; ``ready``: shown again
    (what was found meanwhile is then asked again, by the view)."""

    ready = Signal()

    def __init__(self, index: FaceIndex, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.index = index
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self._job: _GroupJob | None = None
        index.later = self.start

    def start(self, generation: int, found: list) -> None:
        if self._job is not None:
            return
        self._job = _GroupJob(generation, found)
        self._job.signals.done.connect(self._done)
        self.pool.start(self._job)

    def _done(self, generation: int, likeness: dict) -> None:
        self._job = None
        self.index.take(generation, likeness)
        self.ready.emit()

    def stop(self) -> None:
        self.pool.clear()
        self.pool.waitForDone()
