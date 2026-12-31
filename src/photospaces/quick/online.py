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

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QUrl, Signal
from PySide6.QtGui import QDesktopServices

from photospaces.core.located import LOCATABLE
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
        self.opener = lambda url: QDesktopServices.openUrl(QUrl(url))  # The person's browser (tests: their own).

    def quiet(self, service) -> bool:
        return self.page.settings.value(f"online/{service.key}/quiet", False, type=bool)

    def set_quiet(self, service, quiet: bool) -> None:
        self.page.settings.setValue(f"online/{service.key}/quiet", quiet)

    def warned(self, service, text: str, go) -> None:
        """``go()`` after the warning, or at once if « Ne plus me prévenir » was ticked."""
        def then(remember: bool = False) -> None:
            if remember:
                self.page.settings.setValue(f"online/{service.key}/quiet", True)
            go()
        if self.quiet(service):
            then()
        else:
            self.page.questions.warn("En ligne", service.warning(text), "", "Continuer", then)

    def _browse(self, accepts: str, text: str, **values) -> None:
        service = self.services.for_data(accepts)
        if service is None:
            self.page.questions.tell("En ligne", "Aucun service en ligne n'est choisi pour cela.")
            return
        self.warned(service, text, lambda: self.opener(service.address(**values)))

    def wikipedia(self, place_id: str) -> None:
        """« Voir sur Wikipédia »: the browser, on the article (by its Wikidata identifier if known)."""
        places = self.page.library.places
        place = places.get(place_id)
        if place is not None:
            self._browse("subject", place.name, name=place.name, wikidata=places.refs_of(place_id).get("wikidata", ""))

    def map(self, place_id: str) -> None:
        """« Voir sur la carte »: the browser, on OpenStreetMap."""
        places = self.page.library.places
        where = places.coordinates(place_id)
        if where is not None:
            self._browse("coordinates", f"{where[0]:.4f}, {where[1]:.4f}", latitude=where[0], longitude=where[1])

    def rank(self, place_id: str) -> None:
        """« Chercher en ligne pour le ranger… »: a place named by hand put in its place in
        the base (« Fougères » under France › Bretagne › Ille-et-Vilaine), with its photos."""
        place = self.page.library.places.get(place_id)
        service = self.services.for_data("place-name")
        if place is None or service is None:
            return
        self.warned(service, place.name, lambda: self._search(service, place.name, [], place_id))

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
        if self.quiet(service):
            go()
        else:
            questions.warn("Chercher en ligne", service.warning(text),
                           "Ce qui revient (le lieu, où il se trouve) est gardé sur votre ordinateur.",
                           "Chercher", go)

    def _search(self, service, text: str, paths: list, place_id: str | None = None) -> None:
        job = _Search(service, text)
        job.signals.done.connect(lambda found, error: self._found(service, text, paths, found, error, job,
                                                                  place_id))
        if self.background:
            self._jobs.add(job)
            job.setAutoDelete(False)
            self._pool.start(job)
        else:
            job.run()

    def _found(self, service, text: str, paths: list, found: list, error: str, job,
               place_id: str | None = None) -> None:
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
                         lambda i: self._chosen(paths, found[i], service.key, place_id))

    def _chosen(self, paths: list, found, by: str, place_id: str | None) -> None:
        """These photos were taken there; or the place « à ranger » is this one."""
        controller = self.page.controller
        if place_id is not None:
            controller.rank_place(place_id, found)
        else:
            controller.do(LOCATABLE.locate_found, paths, found, by)
