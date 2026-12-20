"""Events (docs/05, « Les événements »; « Événements » of the tab « Étiquettes »).

An event is a subject, as a place is: a node under « Événements » (the node
that carries the role « Événement »: its nodes get the trait Event, the
photos linked to them the trait Happened). Its photos are those the person
puts in it, not all those taken during its dates (decided 2026-12-20); a
photo may be in several events (a birthday during the holidays), and an
event may hold others (« Vacances en Bretagne 2024 » › « Journée à
Cancale »). Its period is said (a genealogy imported, an event without a
photo) or read from its photos.

The categories (« Vie de famille › Anniversaire », « Fêtes › Noël ») are a
small vocabulary written by hand (``data/events.json``, with the GEDCOM and
schema.org names as references): a category's node is made under its
parent's the first time it is used, the person's events go under it.

One operation each, undone by ``engine.undo``. No Qt.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

from .collections import Change
from .places import by_outings, outing_groups
from .search import fold
from .tags import TAGGED, Subject, TagKind
from .views import BaseSource
from .vocabulary import Entry, Vocabulary

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library

DATA = Path(__file__).parent / "data" / "events.json"


@dataclass(frozen=True)
class EventKind(Entry):
    words: tuple[str, ...] = ()  # Found in a name typed (« Anniversaire de Lucie »), folded.
    refs: tuple[tuple[str, str], ...] = ()  # (« gedcom », « BIRT »), (« schema », « BirthEvent »).


class EventKinds(Vocabulary):
    """The categories of events (core/vocabulary.Vocabulary)."""

    name = "events"

    @classmethod
    def load(cls, path: Path = DATA) -> EventKinds:
        return _loaded(path)

    def guess(self, name: str) -> str | None:
        """The category a name says (« Anniversaire de mariage de Mamie »:
        « wedding_anniversary », the longest words found win), if any."""
        folded = f" {fold(name)} "
        best, length = None, 0
        for kind in self:
            for word in (fold(kind.name), *kind.words):
                if len(word) > length and f" {word} " in folded:
                    best, length = kind.key, len(word)
        return best


@cache
def _loaded(path: Path) -> EventKinds:
    data = json.loads(path.read_text(encoding="utf-8"))
    return EventKinds(EventKind(k["key"], k["name"], tuple(k["parents"]),
                                tuple(fold(w) for w in k.get("words", ())),
                                tuple(k.get("refs", {}).items())) for k in data["kinds"])


@dataclass(frozen=True)
class Event(Subject):
    parent: str | None = None  # The category or event it is in (None: right under « Événements »).
    category: bool = False  # A node of the vocabulary (« Anniversaire »), not one of the person's events.
    start: str = ""  # Its dates, if said (ISO); else read from its photos (``period``).
    end: str = ""


class EventStore(TagKind):
    """The subtree « Événements »: its categories, as the vocabulary has them
    and as the universe holds them once used, and the person's events."""

    key = "events"
    label = "Événements"
    role = "Événement"
    root_name = "Événements"
    opens_by_click = True
    ready_alone = True  # Offered in the tab without a recogniser: the person says.

    def __init__(self, engine, author: str | None = None, kinds: EventKinds | None = None) -> None:
        super().__init__(engine, author)
        self.vocabulary = kinds or EventKinds.load()
        self._said: tuple = (None, {})

    def _subject(self, node_id: str, attributes: dict) -> Event:
        parent = self.engine.subjects[node_id].parent
        key = self._key(attributes)
        return Event(node_id, attributes.get("name", ""), key, parent if parent != self.root() else None,
                     bool(key), attributes.get("start") or "", attributes.get("end") or "")

    def first_source(self, recogniser=None):
        return EventsSource(None, "À classer")

    def column(self, library: Library, recogniser=None) -> list:
        return events_column(library)

    def children(self, event_id: str | None) -> list[Event]:
        return [e for e in self if e.parent == event_id]

    def events(self) -> list[Event]:
        """The person's events (not the categories)."""
        return [e for e in self if not e.category]

    def category_of(self, event_id: str) -> Event | None:
        """The nearest category above it (or itself)."""
        event = self.get(event_id)
        while event is not None and not event.category:
            event = self.get(event.parent) if event.parent else None
        return event

    def title(self, event_id: str) -> str:
        """« Anniversaire de Lucie (Anniversaire) »: its name, and its category if it is not it."""
        event = self.get(event_id)
        if event is None:
            return ""
        category = self.category_of(event.parent) if event.parent else None
        if category is None or event.category or fold(category.name) in fold(event.name):
            return event.name
        return f"{event.name} ({category.name})"

    def said(self) -> dict[str, set[str]]:
        """Every photo put in an event: element → its events (kept until the universe changes)."""
        if self._said[0] == self.engine.changes:
            return self._said[1]
        root = self.root()
        found: dict[str, set[str]] = {}
        if root is not None:
            nodes = self.engine.descendants(root)
            for link in self.engine.links(TAGGED):
                if link.target in nodes:
                    found.setdefault(link.source, set()).add(link.target)
        self._said = (self.engine.changes, found)
        return found

    def period(self, event_id: str, library: Library) -> tuple[date, date] | None:
        """Its dates: said, else from the first to the last of its photos (and its events')."""
        event = self.get(event_id)
        if event is None:
            return None
        if event.start:
            start = date.fromisoformat(event.start)
            return start, date.fromisoformat(event.end) if event.end else start
        days = [e.taken_at.date() for e in library.elements_of(self.tagged_below(event_id)) if e.taken_at]
        return (min(days), max(days)) if days else None

    def row_verbs(self, subject_id: str) -> list[tuple[str, str, bool]]:
        return [("rename", "Renommer…", True)]

    # -- facts, one operation each -------------------------------------------------------

    def add(self, elements: Iterable[str], event_id: str) -> Change:
        """These photos are in the event (those already there stay)."""
        there = set(self.tagged(event_id))
        wanted = [e for e in dict.fromkeys(elements) if e not in there]
        if not wanted:
            return Change(event_id, None)
        with self.engine.operation(f"Événement : {self.get(event_id).name}", self.author) as op:
            for element in wanted:
                self.engine.link(TAGGED, element, event_id)
        return Change(event_id, op)

    def create(self, elements: Iterable[str], name: str, category: str | None = None,
               parent: str | None = None) -> Change:
        """A new event ``name``, in ``parent`` (an event or a category's node),
        else under its category (``category``: the vocabulary's key, its node
        made if need be), else right under « Événements »; these photos in it."""
        name = name.strip()
        with self.engine.operation(f"Nouvel événement : {name}", self.author) as op:
            if parent is None and category is not None and category in self.vocabulary:
                parent = self._made(category)
            event_id = self.engine.create("Subject", {"name": name}, parent=parent) if parent \
                else self._new(name)
            for element in dict.fromkeys(elements):
                self.engine.link(TAGGED, element, event_id)
        return Change(event_id, op)

    def remove(self, elements: Iterable[str], event_id: str) -> Change:
        """These photos are no longer in the event, nor in any event in it."""
        nodes, wanted = self.below(event_id), set(elements)
        links = [link.id for node in nodes for link in self.engine.links(TAGGED, target=node)
                 if link.source in wanted]
        if not links:
            return Change(event_id, None)
        with self.engine.operation(f"Retirer de « {self.get(event_id).name} »", self.author) as op:
            for link in links:
                self.engine.unlink(link)
        return Change(event_id, op)


@dataclass(frozen=True)
class EventsSource(BaseSource):
    """Photos, as the tab « Étiquettes » shows them for events: ``event``
    None, those in no event yet (« À classer »); an event or a category,
    its photos and those of every event in it. By outing, the latest first."""

    event: str | None = None
    label: str = "À classer"
    container = "Subject"
    keeps_order = True
    memo: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def key(self) -> str:
        return f"event:{self.event}" if self.event else "events:unsaid"

    @property
    def subject(self) -> str | None:
        return self.event

    def tag(self, library: Library) -> str | None:
        return f"Événement : {self.label}" if self.event else "À classer"

    def empty_text(self, library: Library) -> str:
        return "Aucune photo dans cet événement." if self.event else "Toutes les photos sont dans un événement."

    def as_rule(self, library: Library, query) -> None:
        return None

    def unsaid(self, library: Library) -> list:
        said = library.events.said()
        return [e for e in library.elements() if e.kind.value in ("photo", "video") and e.id not in said]

    def elements(self, library: Library) -> list:
        events = library.events
        said = library.elements_of(events.tagged_below(self.event)) if self.event else self.unsaid(library)
        return by_outings(self.memo, said, [], library.cameras.offsets(), {})

    def groups(self, members: list) -> list[Group]:
        return outing_groups(self.memo, members)


def events_column(library: Library) -> list:
    """The column of the page « Étiquettes », type « Événements »: the photos
    in no event, then the tree of categories and events, each with the photos
    of its branch."""
    from .containers import Entry as Line, Section
    events = library.events
    counted: dict[str, set] = {}
    for element, nodes in events.said().items():
        for node in nodes:
            event = events.get(node)
            while event is not None:
                counted.setdefault(event.id, set()).add(element)
                event = events.get(event.parent) if event.parent else None

    def line(event: Event) -> Line:
        children = sorted((line(c) for c in events.children(event.id) if counted.get(c.id)),
                          key=lambda e: (-e.count, e.sort))
        return Line(f"event:{event.id}", event.name, EventsSource(event.id, event.name),
                    len(counted[event.id]), sort=event.name.casefold(), icon="calendar",
                    tooltip=f"Les photos de « {event.name} »", children=tuple(children), menu=True)
    roots = sorted((line(e) for e in events.children(None) if counted.get(e.id)),
                   key=lambda e: (-e.count, e.sort))
    unsaid = EventsSource(None, "À classer")
    top = [Line("events:unsaid", "À classer", unsaid, len(unsaid.unsaid(library)), icon="calendar",
                tooltip="Les photos qui ne sont encore dans aucun événement, par sortie")]
    return [(Section("events-top", ""), top),
            (Section("events", "Événements",
                     "Cochez les photos d'un moment, puis « Événement… » : il vient ici."), roots)]
