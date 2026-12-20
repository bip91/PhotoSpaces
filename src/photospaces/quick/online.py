"""Online services in the page (core/online): « Chercher le lieu en ligne… ».

The warning first (what leaves, to whom), unless the person ticked « Ne plus
me prévenir » for that service (kept in the device's settings); the request
in a worker thread (the network makes one wait); then the places found to
choose from; the one chosen is put in its place in the base and the photos
are linked to it: one step on the undo stack.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from photospaces.core.online import OnlineServices


class _Signals(QObject):
    done = Signal(object, str)  # The candidates, or an error's text.


class _Search(QRunnable):
    def __init__(self, service, text: str) -> None:
        super().__init__()
        self.service, self.text, self.signals = service, text, _Signals()

    def run(self) -> None:
        try:
            found = self.service.search(self.text)
        except Exception as error:  # The network, the service: said to the person, not raised.
            self.signals.done.emit([], str(error) or type(error).__name__)
            return
        self.signals.done.emit(found, "")


class Online(QObject):
    def __init__(self, page, services: OnlineServices | None, background: bool = True) -> None:
        super().__init__(page)
        self.page = page
        self.services = services if services is not None else OnlineServices([])
        self.background = background  # Tests search at once, without a thread.
        self._pool = QThreadPool(self)
        self._jobs: set = set()

    def _quiet(self, service) -> bool:
        return self.page.settings.value(f"online/{service.key}/quiet", False, type=bool)

    def locate(self, paths: Sequence[Path], text: str) -> None:
        """« Chercher le lieu en ligne… »: ``text`` sent to the service for places."""
        questions = self.page.questions
        service = self.services.for_data("place-name")
        if service is None:
            questions.tell("Chercher en ligne", "Aucun service en ligne n'est choisi pour les lieux.")
            return
        paths, text = list(paths), text.strip()
        if not text or not paths:
            return

        def go(remember: bool = False) -> None:
            if remember:
                self.page.settings.setValue(f"online/{service.key}/quiet", True)
            self._search(service, text, paths)
        if self._quiet(service):
            go()
        else:
            questions.warn("Chercher en ligne", service.warning(text),
                           "Ce qui revient (le lieu, où il se trouve) est gardé sur votre ordinateur.",
                           "Chercher", go)

    def _search(self, service, text: str, paths: list) -> None:
        job = _Search(service, text)
        job.signals.done.connect(lambda found, error: self._found(service, text, paths, found, error, job))
        if self.background:
            self._jobs.add(job)
            job.setAutoDelete(False)
            self._pool.start(job)
        else:
            job.run()

    def _found(self, service, text: str, paths: list, found: list, error: str, job) -> None:
        self._jobs.discard(job)
        questions = self.page.questions
        if error:
            questions.tell("Chercher en ligne", f"La recherche de « {text} » n'a pas abouti.", error)
            return
        if not found:
            questions.tell("Chercher en ligne", f"{service.name} ne connaît aucun lieu « {text} ».",
                           "Essayez un autre nom, ou « Nouveau lieu… » pour le nommer vous-même.")
            return
        questions.choose("Chercher en ligne", f"Les lieux « {text} » trouvés par {service.name} :",
                         [c.label for c in found], "Localiser",
                         lambda i: self.page.controller.locate_found(paths, found[i], service.key))
