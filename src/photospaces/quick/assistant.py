"""« ! » in « Que faire ? »: a request in the person's own words
(presentation/requests reads it, here, by rules). It prepares, the person says yes:
the photos it names are shown by the tags of the search bar, and what is to be done
with them waits on a card that says on how many. The card follows the tags: one taken
away because it was misread changes the photos, and their number."""

from __future__ import annotations

import dataclasses

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core import AllSource, Kind, Query, View, traits
from photospaces.core.suggest import folder_criteria, known_criteria
from photospaces.presentation.actions import ActionSuggester, find
from photospaces.presentation.requests import Dates, Kinds, Names, Ratings, Request, Requests
from photospaces.presentation.targets import Asked

from .text import plural

MARK = "!"
EXAMPLES = "Dites ce que vous voulez : « les photos de Lucie en 2023 », « un diaporama de Noël »…"


@dataclasses.dataclass(frozen=True)
class RequestLine:
    """What was understood, as a line of the list; or what is said of it (not to be chosen)."""

    text: str
    request: Request | None = None
    detail: str = ""

    count = ""

    @property
    def enabled(self) -> bool:
        return self.request is not None

    def choose(self, page) -> None:
        page.assistant.prepare(self.request)


def _not_read(request: Request) -> list[str]:
    said = [f"Pas compris : {', '.join(f'« {w} »' for w in request.unread)}"] if request.unread else []
    return said + list(request.notes)


class Assistant(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.request: Request | None = None  # Prepared: what waits for a yes, or is an answer.
        page.searchChanged.connect(self._follow)
        page.viewChanged.connect(self._follow)
        page.tabChanged.connect(self._follow)

    # -- while it is written -------------------------------------------------------------

    @staticmethod
    def asked(text: str) -> bool:
        return text.lstrip().startswith(MARK)

    def lines(self, text: str) -> list:
        """What is understood so far, first; then what is not."""
        text = text.lstrip()[len(MARK):].strip()
        if not text:
            return [RequestLine(EXAMPLES)]
        actions = self.page.actions
        here = actions.line_suggester()
        photo = traits.kind_traits(self.page.library, Kind.PHOTO) | {traits.APPLICATION}
        photos = ActionSuggester(dataclasses.replace(here.context, traits=photo, checks=True))
        request = Requests(self._readers(), here.context,
                           lambda spec, described: (photos if described else here).relevant(spec)).read(text)
        if request.refused:
            return [RequestLine(request.refused)]
        found, invocation = [], request.invocation
        if request.criteria:
            if invocation is not None:
                said = f"Montrer {request.subject}, puis : {invocation.label}"
            else:
                said = f"{'Compter' if request.count else 'Montrer'} : {request.subject}"
            found.append(RequestLine(said, request))
        elif invocation is not None:  # On the photos designated: a line like the others.
            found.append(actions.on_target(here.suggested(find(invocation.action), invocation.argument,
                                                          invocation.label)))
        else:
            found.append(RequestLine("Je n'ai pas compris quelles photos, ni quoi en faire."))
        return found + [RequestLine(said) for said in _not_read(request)]

    def _readers(self) -> list:
        library = self.page.library
        known = known_criteria(library)
        used = {name for name, _ in known["Shows.things"]}
        return [Names([c for found in known.values() for c in found] + folder_criteria(library),
                      [c.name for c in library.things.categories if c.name not in used]),
                Dates(), Kinds(), Ratings()]

    # -- the card ------------------------------------------------------------------------

    def prepare(self, request: Request) -> None:
        """Its photos shown; the rest waits."""
        page = self.page
        self.request = None
        page.setTab("photos")
        page.query = Query(request.criteria)
        page.set_view(View(AllSource()))
        if request.invocation is not None or request.count or not page.grid.members:
            self.request = request
        self.changed.emit()

    def _follow(self) -> None:
        """What is shown changed: the card is about it, or about nothing any more."""
        if self.request is None:
            return
        page = self.page
        if page.tab != "photos" or not page.query or not isinstance(page.view.source, AllSource):
            self.request = None
        self.changed.emit()

    def _name(self) -> str:
        return Request("", self.page.query.criteria).subject

    def _target(self) -> Asked:
        return Asked(tuple(self.page.view_photos()), name=self._name())

    def _blocked(self) -> str:
        """Why it cannot be done on them now."""
        members = self.page.grid.members
        suggester = self.page.actions.suggester_of(members)
        return suggester.blocked(find(self.request.invocation.action))

    @Property(bool, notify=changed)
    def shown(self) -> bool:
        return self.request is not None

    @Property(str, notify=changed)
    def text(self) -> str:
        if self.request is None:
            return ""
        n, invocation = len(self.page.grid.members), self.request.invocation
        if not n:
            return f"Aucune photo : {self._name()}"
        if invocation is None:
            return f"{plural(n, 'photo')} : {self._name()}"
        return invocation.label.rstrip("…")

    @Property(str, notify=changed)
    def detail(self) -> str:
        if self.request is None:
            return ""
        said = _not_read(self.request)
        if self.request.invocation is not None and self.page.grid.members:
            blocked = self._blocked()
            said.insert(0, blocked[0].upper() + blocked[1:] + "." if blocked else
                        f"Sur : {self._name()}. Si ce n'est pas cela, retirez une étiquette en haut.")
        return "\n".join(said)

    @Property(str, notify=changed)
    def yes(self) -> str:
        """The button that does it, on how many photos; empty: nothing to do."""
        if self.request is None or self.request.invocation is None or not self.page.grid.members or self._blocked():
            return ""
        n = len(self.page.grid.members)
        return f"Oui, sur ces {plural(n, 'photo')}" if n > 1 else "Oui, sur cette photo"

    @Slot()
    def accept(self) -> None:
        if not self.yes:
            return
        invocation, target = self.request.invocation, self._target()
        self.dismiss()
        self.page.actions.run(invocation, target)

    @Slot()
    def dismiss(self) -> None:
        """« Non »: nothing is done; the photos stay shown."""
        if self.request is not None:
            self.request = None
            self.changed.emit()
