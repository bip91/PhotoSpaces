"""« Corriger automatiquement », on one photo or on many: each is measured on
its own (core/edits.measure_balance, ~0,1 s: it reads the file), in worker
threads when there are several, then all are corrected in one undo step
(core/editable). « Arrêter » before the end: nothing is changed.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThread, QThreadPool, Signal

from photospaces.core.editable import EDITABLE
from photospaces.core.edits import measure_balance
from photospaces.quick.text import number, plural

TITLE = "Corriger automatiquement"


class _Signals(QObject):
    measured = Signal(int, str, object)  # The run, the photo, its balance (None: unreadable).


class _Job(QRunnable):
    def __init__(self, run: int, element_id: str, path: Path, recipe, signals: _Signals) -> None:
        super().__init__()
        self.args = run, element_id, path, recipe
        self.signals = signals

    def run(self) -> None:
        run, element_id, path, recipe = self.args
        try:
            found = measure_balance(path, recipe)
        except Exception:  # Said as unreadable, at the end.
            found = None
        self.signals.measured.emit(run, element_id, found)


class Correcting(QObject):
    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(max(1, QThread.idealThreadCount() // 2))
        self._signals = _Signals(self)
        self._signals.measured.connect(self._measured)
        self._run = 0  # A run stopped: what still comes from it is ignored.
        self._found: dict[str, object] = {}
        self._wanted = 0

    @property
    def running(self) -> bool:
        return self._wanted > 0

    def start(self, paths: Iterable[Path]) -> None:
        library = self.page.library
        elements = library.elements_of(library.ids_of(p for p in paths if library.edits.can_take(p)))
        if not elements:
            return
        if self.running:
            self.page.questions.tell(TITLE, "Une correction est déjà en cours : attendez qu'elle finisse.")
            return
        if len(elements) == 1:  # At once.
            (e,) = elements
            self._done({e.id: measure_balance(e.path, library.edits.of(e))})
            return
        self._run += 1
        self._found, self._wanted = {}, len(elements)
        self._say()
        for e in elements:
            self.pool.start(_Job(self._run, e.id, e.path, library.edits.of(e), self._signals))

    def stop(self) -> None:
        """« Arrêter »: nothing is changed."""
        if self.running:
            self.pool.clear()
            self._end()

    def close(self) -> None:
        self.stop()
        self.pool.waitForDone()

    def _say(self) -> None:
        self.page.progress.set(f"Correction automatique : {number(len(self._found))} photos mesurées sur "
                               f"{number(self._wanted)}", len(self._found), self._wanted)

    def _end(self) -> dict:
        found, self._found, self._wanted = self._found, {}, 0
        self._run += 1
        self.page.progress.set("", 0, 0)
        return found

    def _measured(self, run: int, element_id: str, balance) -> None:
        if run != self._run:
            return
        self._found[element_id] = balance
        self._say()
        if len(self._found) == self._wanted:
            self._done(self._end())

    def _done(self, found: dict) -> None:
        """``found``: by photo, its balance; an empty one: nothing to correct."""
        balances = {i: b for i, b in found.items() if b}
        unread, one = sum(b is None for b in found.values()), len(found) == 1
        if balances:
            self.page.controller.do_on(EDITABLE.correct, list(balances), balances)
        if unread:
            self.page.questions.tell(TITLE, "Cette photo ne peut pas être lue maintenant." if one else
                                     f"{plural(unread, 'photo')} n'ont pas pu être lues : elles restent comme elles étaient."
                                     if unread > 1 else "Une photo n'a pas pu être lue : elle reste comme elle était.")
        elif not balances:
            self.page.questions.tell(TITLE, "Rien à corriger : les couleurs et les tons de "
                                            f"{'cette photo' if one else 'ces photos'} sont déjà justes.")


__all__ = ["Correcting"]
