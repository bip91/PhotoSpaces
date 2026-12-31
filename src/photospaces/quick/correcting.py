"""« Corriger automatiquement », on one photo or on many: each is measured on
its own (core/edits.measure_balance, ~0,1 s: it reads the file), in worker
threads when there are several, then all are corrected in one undo step
(core/editable). « Arrêter » before the end: nothing is changed.
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject

from photospaces.core.editable import EDITABLE
from photospaces.core.edits import measure_balance
from photospaces.quick.batch import Batch
from photospaces.quick.text import number, plural

TITLE = "Corriger automatiquement"


class Correcting(QObject):
    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.batch = Batch(self)

    @property
    def running(self) -> bool:
        return self.batch.running

    def start(self, paths: Iterable[Path]) -> None:
        paths = list(paths)
        self.page.fetching.then(paths, lambda: self._start(paths))

    def _start(self, paths: list[Path]) -> None:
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
        self.batch.start({e.id: partial(measure_balance, e.path, library.edits.of(e)) for e in elements},
                         self._say, self._measured)

    def stop(self) -> None:
        """« Arrêter »: nothing is changed."""
        if self.running:
            self.batch.stop()
            self.page.progress.set("", 0, 0)

    def _say(self, done: int, total: int) -> None:
        self.page.progress.set(f"Correction automatique : {number(done)} photos mesurées sur {number(total)}",
                               done, total)

    def _measured(self, found: dict) -> None:
        self.page.progress.set("", 0, 0)
        self._done({i: None if isinstance(b, Exception) else b for i, b in found.items()})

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
