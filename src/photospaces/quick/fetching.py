"""Photos on a server (core/cloudfiles), brought here when they are needed whole: the one seen
large, in passing (``want``: its thumbnail is shown meanwhile); those something is about to be
done with, first (``then``), counted, and stopped by « Arrêter »."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from photospaces.core.nextcloud import CloudError
from photospaces.quick.batch import Batch
from photospaces.quick.text import number, plural

AGAIN_S = 60.0  # One that could not be brought is not asked for again before.
WANTED = 12  # The last photos seen: those passed quickly are not waited for.


class Fetching(QObject):
    arrived = Signal()  # Photos wanted are here: what shows them asks again.

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page, self.library = page, page.library
        self.batch = Batch(self, threads=3)
        self._passing = Batch(self, threads=2)
        self._wanted: list[Path] = []
        self._missed: dict[Path, float] = {}
        self._soon = QTimer(self, singleShot=True, interval=0)  # A page's photos are asked for together.
        self._soon.timeout.connect(self._next)

    def _far(self, path: Path):
        element = self.library.get(path)
        return element if element is not None and self.library.is_far(element) else None

    def _bring(self, element) -> Callable[[], None]:
        return partial(self.library.accesses[element.root].bring, element.path)

    # -- in passing ---------------------------------------------------------------------

    def want(self, path: Path) -> None:
        """Shown large now, or about to be. (Asked for while drawing: nothing is said here.)"""
        if path in self._wanted or self._far(path) is None or time.monotonic() - self._missed.get(path, -AGAIN_S) < AGAIN_S:
            return
        self._wanted = [*self._wanted, path][-WANTED:]
        if not self._passing.running:
            self._soon.start()

    def _next(self) -> None:
        now = {p: self._bring(e) for p in reversed(self._wanted) if (e := self._far(p)) is not None}
        self._wanted = list(reversed(now))
        some = dict(list(now.items())[:2])  # The last seen first.
        if some and not self._passing.running:
            self._passing.start(some, lambda done, total: None, self._came)

    def _came(self, found: dict) -> None:
        self._wanted = [p for p in self._wanted if p not in found]
        wrong = [str(e) for e in found.values() if isinstance(e, Exception)]
        for path, error in found.items():
            if isinstance(error, Exception):
                self._missed[path] = time.monotonic()
        if len(wrong) < len(found):
            self._here()
        if wrong:
            self.page.notice.say(wrong[0])
        if self._wanted:
            self._soon.start()

    def _here(self) -> None:
        self.arrived.emit()
        self.page.controller.read_dates()  # Those the server had not read.

    # -- first --------------------------------------------------------------------------

    def then(self, paths: Iterable[Path], go: Callable[[], None]) -> None:
        """``go`` once their files are here: now, if they are."""
        far = {e.path: self._bring(e) for e in map(self._far, dict.fromkeys(paths)) if e is not None}
        if not far:
            go()
            return
        if self.batch.running:
            self.page.notice.say("Des photos arrivent déjà : attendez un instant.")
            return
        self.batch.start(far, self._say, partial(self._all, go))

    def _say(self, done: int, total: int) -> None:
        self.page.progress.set(f"Les photos arrivent : {number(done)} sur {number(total)}", done, total)

    def _all(self, go: Callable[[], None], found: dict) -> None:
        self.page.progress.set("", 0, 0)
        wrong = [e for e in found.values() if isinstance(e, Exception)]
        if len(wrong) < len(found):
            self._here()
        if wrong:  # Nothing half done.
            why = next((e for e in wrong if isinstance(e, CloudError)), wrong[0])
            self.page.questions.tell("Photos en ligne", f"{plural(len(wrong), 'photo')} "
                                     f"{'n’ont' if len(wrong) > 1 else 'n’a'} pas pu arriver : rien n'est fait.", str(why))
        else:
            go()

    def stop(self) -> None:
        """« Arrêter »: what was to be done with them is not."""
        if self.batch.running:
            self.batch.stop()
            self.page.progress.set("", 0, 0)

    def close(self) -> None:
        self.batch.close()
        self._passing.close()


__all__ = ["Fetching"]
