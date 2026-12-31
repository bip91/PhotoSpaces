"""The same work on each of several photos, in worker threads: counted as it goes, its
results all given at the end, on the main thread (an ``Exception``: that one failed);
stopped before, none is."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThread, QThreadPool, Signal


class _Signals(QObject):
    done = Signal(int, object, object)  # The run, the key, what was found (an Exception: it failed).


class _Job(QRunnable):
    def __init__(self, run: int, key, work: Callable[[], Any], signals: _Signals) -> None:
        super().__init__()
        self.args = run, key, work
        self.signals = signals

    def run(self) -> None:
        run, key, work = self.args
        try:
            found = work()
        except Exception as error:  # Said by who asked, at the end.
            found = error
        self.signals.done.emit(run, key, found)


class Batch(QObject):
    def __init__(self, parent: QObject, threads: int = 0) -> None:
        """``threads``: at once; by default, half of what the machine has."""
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(threads or max(1, QThread.idealThreadCount() // 2))
        self._signals = _Signals(self)
        self._signals.done.connect(self._one)
        self._run = 0  # A run stopped: what still comes from it is ignored.
        self._order: list = []
        self._found: dict = {}
        self._say: Callable[[int, int], None] = lambda done, total: None
        self._then: Callable[[dict], None] = lambda found: None

    @property
    def running(self) -> bool:
        return bool(self._order)

    def start(self, works: dict[Any, Callable[[], Any]], say: Callable[[int, int], None],
              then: Callable[[dict], None]) -> None:
        """``works``: by key, what to do; ``say(done, total)``; ``then(results, in the order given)``."""
        self.stop()
        self._order, self._found, self._say, self._then = list(works), {}, say, then
        say(0, len(works))
        for key, work in works.items():
            self.pool.start(_Job(self._run, key, work, self._signals))

    def stop(self) -> None:
        self.pool.clear()
        self._run += 1
        self._order, self._found = [], {}

    def close(self) -> None:
        self.stop()
        self.pool.waitForDone()

    def _one(self, run: int, key, found) -> None:
        if run != self._run:
            return
        self._found[key] = found
        self._say(len(self._found), len(self._order))
        if len(self._found) == len(self._order):
            results = {k: self._found[k] for k in self._order}
            self.stop()
            self._then(results)


__all__ = ["Batch"]
