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
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

from .collections import Change
from .people import REJECTED
from .places import by_outings, outing_groups
from .proposals import Proposal
from .search import fold
from .elements import SHOT
from .tags import TAGGED, Subject, TagKind
from .topics import OCCASION
from .views import BaseSource
from .vocabulary import Entry, Vocabulary

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library

DATA = Path(__file__).parent / "data" / "events.json"
COUNTRY = "FR"  # Whose public holidays are proposed (later: the person's settings).
# What proposes an event (and the version of its rule): the outing a photo is in, the
# period of an event, a public holiday.
BY_OUTING, BY_PERIOD, BY_HOLIDAY = "outings:1", "dates:1", "holidays:1"
BY_BIRTHDAY = "birthdays:2"  # A photo taken within a week of a person's birthday.
BIRTHDAY_WEEK = 7  # Days before or after (decided 2026-12-20).
MADE = (BY_HOLIDAY, BY_BIRTHDAY)  # Proposals of an event still to make: their subject is a category's key.
CONCERNS = "concerns"  # Event → person, with her role.
# Who an event is about, and as what (GEDCOM's roles), as the person reads it.
ROLES = {"principal": "La personne principale", "husband": "Époux", "wife": "Épouse",
         "parent": "Parent", "witness": "Témoin", "guest": "Invité"}
# An event longer than this proposes nothing by its period (a photo put in it by mistake
# would stretch it over years): by its outings only.
LONGEST = 31
# A public holiday's category (by the name the library ``holidays`` gives it in French).
HOLIDAYS = {"Jour de l'an": "new_year", "Lundi de Pâques": "easter", "Pâques": "easter",
            "Fête nationale": "national_day", "Noël": "christmas"}


def parse_day(text: str) -> date | None:
    """A day as typed: « 14/06/1975 », « 14-6-1975 », « 1975-06-14 », « 14 juin 1975 »."""
    from .search import MONTHS_FR
    text = fold(text.strip())
    try:
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := re.fullmatch(r"(\d{1,2})[/.\- ](\d{1,2})[/.\- ](\d{4})", text):
            return date(int(m[3]), int(m[2]), int(m[1]))
        if m := re.fullmatch(r"(?:1er|(\d{1,2}))\s+(\w+)\s+(\d{4})", text):
            months = {fold(n): i + 1 for i, n in enumerate(MONTHS_FR)}
            if m[2] in months:
                return date(int(m[3]), months[m[2]], int(m[1] or 1))
    except ValueError:
        return None
    return None


def parse_period(text: str) -> tuple[date, date] | None:
    """« 14/07/2024 », or « 14/07/2024 – 20/07/2024 » (also « au », « - » between)."""
    parts = [p for p in re.split(r"\s+(?:–|—|-|au)\s+", text.strip()) if p]
    days = [parse_day(p) for p in parts]
    if not days or None in days or len(days) > 2:
        return None
    start, end = days[0], days[-1]
    return (start, end) if start <= end else None


def say_day(day: date) -> str:
    return f"{day.day:02d}/{day.month:02d}/{day.year}"


def holidays_of(years: Iterable[int], country: str = COUNTRY) -> dict[date, str]:
    """The public holidays of these years: day → its name (« Fête nationale »).
    Kept (the same years, a fresh copy each time): 35 ms to work out for twenty years."""
    return dict(_holidays(tuple(sorted(set(years))), country))


@lru_cache(maxsize=8)
def _holidays(years: tuple[int, ...], country: str) -> tuple:
    import holidays
    if not years:
        return ()
    return tuple(holidays.country_holidays(country, years=list(years), language="fr").items())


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
    topic = OCCASION
    label = "Événements"
    role = "Événement"
    root_name = "Événements"
    opens_by_click = True
    ready_alone = True  # Offered in the tab without a recogniser: the person says.

    def __init__(self, engine, author: str | None = None, kinds: EventKinds | None = None) -> None:
        super().__init__(engine, author)
        self.vocabulary = kinds or EventKinds.load()
        self._said: tuple = (None, {})
        self._proposed: tuple = (None, {})
        self._rejected: tuple = (None, {})
        self._births: tuple = (None, {})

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

    def known(self, library: Library) -> tuple[tuple[str, str], ...]:
        """The person's events (not the categories), the one of the latest photo first."""
        events = self.events()
        if not events:
            return ()
        latest: dict[str, float] = {}
        when = {e.id: e.sort_key[0] for e in library.elements_of(list(self.said()))}
        for element, nodes in self.said().items():
            for node in nodes if element in when else ():
                latest[node] = max(latest.get(node, 0.0), when[element])
        return tuple((e.id, self.title(e.id))
                     for e in sorted(events, key=lambda e: (-latest.get(e.id, 0.0), e.name.casefold())))

    def said(self) -> dict[str, set[str]]:
        """Every photo put in an event: element → its events (kept until links change)."""
        if self._said[0] == self.engine.link_changes:
            return self._said[1]
        root = self.root()
        found: dict[str, set[str]] = {}
        if root is not None:
            for source, target in self.engine.pairs(TAGGED, self.engine.descendants(root)):
                found.setdefault(source, set()).add(target)
        self._said = (self.engine.link_changes, found)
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

    def _periods(self, library: Library, said: dict) -> list[tuple[int, tuple[date, date], str]]:
        """(days, period, event) of every event of a month at most: ``period``
        for all at once, the photos of each read from ``said``."""
        days_of: dict[str, list[date]] = {}
        for e in library.elements_of(said):
            if e.taken_at is not None:
                day = e.taken_at.date()
                for event in said[e.id]:
                    days_of.setdefault(event, []).append(day)
        found = []
        for event in self.events():
            if event.start:
                start = date.fromisoformat(event.start)
                period = (start, date.fromisoformat(event.end) if event.end else start)
            else:
                days = [d for node in self.below(event.id) for d in days_of.get(node, ())]
                period = (min(days), max(days)) if days else None
            if period is not None and (period[1] - period[0]).days <= LONGEST:
                found.append(((period[1] - period[0]).days, period, event.id))
        return found

    def row_verbs(self, subject_id: str) -> list[tuple[str, str, bool]]:
        event = self.get(subject_id)
        if event is None or event.category:
            return [("rename", "Renommer…", True)]
        return [("dates", "Dates…", True), ("person", "Ajouter une personne…", True),
                ("rename", "Renommer…", True)]

    # -- its people: the start of the genealogy ---------------------------------------------

    def people_of(self, event_id: str) -> list[tuple[str, str]]:
        """Who the event is about: (person, role)."""
        return [(link.target, link.attributes.get("role") or "principal")
                for link in self.engine.links(CONCERNS, source=event_id)]

    def events_of(self, person_id: str, role: str | None = None) -> list[Event]:
        found = [link.source for link in self.engine.links(CONCERNS, target=person_id)
                 if role is None or (link.attributes.get("role") or "principal") == role]
        return [e for e in (self.get(i) for i in found) if e is not None]

    def involve(self, event_id: str, person_id: str, role: str = "principal") -> Change:
        """The event is about this person, as ``role`` (her role changed if she was there). One operation."""
        links = self.engine.links(CONCERNS, source=event_id, target=person_id)
        if links and (links[0].attributes.get("role") or "principal") == role:
            return Change(event_id, None)
        with self.engine.operation(f"{self.get(event_id).name} : {ROLES.get(role, role)}", self.author) as op:
            for link in links:
                self.engine.unlink(link.id)
            self.engine.link(CONCERNS, event_id, person_id, {"role": role})
        return Change(event_id, op)

    def set_dates(self, event_id: str, start: date | None, end: date | None = None) -> Change:
        """Its dates said (None: read from its photos again). One operation."""
        values = {"start": start.isoformat() if start else None,
                  "end": (end or start).isoformat() if start else None}
        node = self.engine.get(event_id)
        if all(node.attributes.get(k) == v for k, v in values.items()):
            return Change(event_id, None)
        with self.engine.operation(f"Dates : {self.get(event_id).name}", self.author) as op:
            self.engine.update(event_id, values, expected_rev=None)
        return Change(event_id, op)

    def birth(self, person_id: str) -> Event | None:
        """Her birth: an event of the category « Naissance » she is the principal of."""
        births = self.below(self.of("birth").id) if self.of("birth") is not None else set()
        return next((e for e in self.events_of(person_id, "principal") if e.id in births), None)

    def births(self) -> dict[str, date]:
        """Person → the day she was born, as her birth event says (kept until the universe changes);
        else as her ``born`` said, in a universe that had it."""
        if self._births[0] == self.engine.changes:
            return self._births[1]
        found: dict[str, date] = {}
        root = self.of("birth")
        if root is not None:
            for node in self.below(root.id):
                event = self.get(node)
                if event is None or event.category or not event.start:
                    continue
                for person, role in self.people_of(node):
                    if role == "principal":
                        found.setdefault(person, date.fromisoformat(event.start))
        for node_id, node in self.engine.subjects.items():
            born = node.attributes.get("born")
            if born and node_id not in found:
                try:
                    found[node_id] = date.fromisoformat(born)
                except ValueError:
                    pass
        self._births = (self.engine.changes, found)
        return found

    def born(self, person_id: str) -> date | None:
        return self.births().get(person_id)

    def set_born(self, person_id: str, day: date, name: str) -> Change:
        """She was born on ``day``: her birth event (« Naissance de Lucie », under
        « Vie de famille › Naissance ») made the first time, its date changed after.
        The same way for the person and for other tools. One operation."""
        event = self.birth(person_id)
        if event is not None and event.start == day.isoformat() and (event.end or event.start) == event.start:
            return Change(event.id, None)
        with self.engine.operation(f"Naissance de {name}", self.author) as op:
            if event is None:
                event_id = self.engine.create("Subject", {"name": f"Naissance de {name}", "start": day.isoformat(),
                                                          "end": day.isoformat()}, parent=self._made("birth"))
                self.engine.link(CONCERNS, event_id, person_id, {"role": "principal"})
            else:
                event_id = event.id
                self.engine.update(event_id, {"start": day.isoformat(), "end": day.isoformat()}, expected_rev=None)
        return Change(event_id, op)

    # -- proposals: computed, never in the universe ----------------------------------------

    def rejected(self) -> dict[str, set[str]]:
        """« Pas cet événement »: element → the nodes (events, categories) it is not of."""
        if self._rejected[0] == self.engine.changes:
            return self._rejected[1]
        root, found = self.root(), {}
        if root is not None:
            for source, target in self.engine.pairs(REJECTED, self.engine.descendants(root)):
                found.setdefault(source, set()).add(target)
        self._rejected = (self.engine.changes, found)
        return found

    def proposals(self, library: Library) -> dict[str, Proposal]:
        """By photo, one event proposed, from what is surest: the event most of
        its outing's photos are in; else an event whose period it was taken in
        (the shortest); else, in no event, the public holiday it was taken on
        (« Fête nationale 2024 »: an event to make, its subject the category's
        key). Never one it is in, nor one said not to be. Kept until the
        universe, the files or their dates change."""
        state = (self.engine.changes, len(library), library.dates_read, id(library))
        if self._proposed[0] == state:
            return self._proposed[1]
        said, rejected = self.said(), self.rejected()
        # The photos dated (those the outings are made of), by day: periods, birthdays and
        # public holidays go day by day, then to that day's photos.
        photos: dict[date, list] = {}
        for outing in library.outings():
            for e in outing.elements:
                photos.setdefault(e.taken_at.date(), []).append(e)
        found: dict[str, Proposal] = {}
        titles: dict[str, str] = {}

        def title(event_id: str) -> str:
            return titles.get(event_id) or titles.setdefault(event_id, self.title(event_id))
        if said:
            # The outing: the event most of its photos are in.
            for outing in library.outings():
                counts = Counter(n for e in outing.elements for n in said.get(e.id, ()))
                if not counts:
                    continue
                size, ranked = len(outing.elements), counts.most_common()
                for e in outing.elements:
                    mine, refused = said.get(e.id), rejected.get(e.id)
                    if mine or refused:
                        event, n = next(((ev, n) for ev, n in ranked
                                         if not (mine and ev in mine) and not (refused and ev in refused)),
                                        (None, 0))
                    else:
                        event, n = ranked[0]
                    if event is not None:
                        found[e.id] = Proposal(e, event, title(event), round(n / size, 3), BY_OUTING)
            # The period of an event: the shortest first; by day, the events whose period holds it.
            on_day: dict[date, list[str]] = {}
            for _, (start, end), event in sorted(self._periods(library, said)):
                for k in range((end - start).days + 1):
                    on_day.setdefault(start + timedelta(days=k), []).append(event)
            for day, candidates in on_day.items():
                for e in photos.get(day, ()):
                    if e.id in found:
                        continue
                    mine, refused = said.get(e.id, ()), rejected.get(e.id, ())
                    event = next((ev for ev in candidates if ev not in mine and ev not in refused), None)
                    if event is not None:
                        found[e.id] = Proposal(e, event, title(event), 0.5, BY_PERIOD)
        # A person's birthday, for photos in no event (« Anniversaire de Lucie 2024 »): the
        # nearest within a week before or after (the party is often the weekend around it);
        # a public holiday wins over a birthday that is not that very day.
        days = holidays_of(day.year for day in photos)
        births = self.births()
        if births:
            people = {p.id: p.name for p in self.tree.get("people")} if self.tree and self.tree.get("people") else {}
            by_day: dict[tuple[int, int], list[tuple[str, date]]] = {}
            for person, born in births.items():
                if person in people:
                    by_day.setdefault((born.month, born.day), []).append((person, born))
            refused_birthdays = {e for e, ns in rejected.items() for n in ns
                                 if (k := self.get(n)) is not None and k.key == "birthday"}
            shifts = sorted(range(-BIRTHDAY_WEEK, BIRTHDAY_WEEK + 1), key=lambda k: (abs(k), -k))
            for day, taken in photos.items():
                for shift in shifts:
                    if shift and day in days:
                        break
                    birthday = day - timedelta(days=shift)  # The day it falls on, that year.
                    near = [(p, b) for p, b in by_day.get((birthday.month, birthday.day), ()) if birthday.year > b.year]
                    if near:
                        person = near[0][0]
                        name = f"Anniversaire de {people[person]} {birthday.year}"
                        score = round(0.4 * (1 - abs(shift) / (BIRTHDAY_WEEK + 1)), 3)
                        for e in taken:
                            if e.id not in found and e.id not in said and e.id not in refused_birthdays:
                                found[e.id] = Proposal(e, "birthday", name, score, BY_BIRTHDAY, about=person)
                        break
        # The public holidays, for photos in no event.
        for day, name in days.items():
            key = HOLIDAYS.get(name, "public_holiday")
            for e in photos.get(day, ()):
                if e.id in found or e.id in said:
                    continue
                refused = rejected.get(e.id, set())
                if refused and key in {self.get(n).key for n in refused if self.get(n)}:
                    continue
                found[e.id] = Proposal(e, key, f"{name} {day.year}", 0.4, BY_HOLIDAY)
        self._proposed = (state, found)
        return found

    def confirm(self, proposed: Iterable[Proposal]) -> Change:
        """« C'est bien cela »: each photo in the event proposed to it, what proposed
        it kept on the link; a public holiday's event made under its category the
        first time (« Fête nationale 2024 »). One operation."""
        proposed = list(proposed)
        if not proposed:
            return Change("", None)
        names = ", ".join(dict.fromkeys(p.name for p in proposed))
        first = ""
        with self.engine.operation(f"Événement : {names}", self.author) as op:
            made: dict[tuple[str, str], str] = {}
            for p in proposed:
                event_id = p.subject
                if p.by in MADE:
                    event_id = made.get((p.subject, p.name))
                    if event_id is None:
                        known = next((e for e in self.events() if e.name == p.name), None)
                        event_id = known.id if known is not None else self.engine.create(
                            "Subject", {"name": p.name}, parent=self._made(p.subject))
                        made[(p.subject, p.name)] = event_id
                        if p.about and not self.engine.links(CONCERNS, source=event_id, target=p.about):
                            self.engine.link(CONCERNS, event_id, p.about, {"role": "principal"})
                if not self.engine.links(TAGGED, source=p.element.id, target=event_id):
                    self.engine.link(TAGGED, p.element.id, event_id, {"by": p.by})
                first = first or event_id
        return Change(first, op)

    def refuse(self, proposed: Iterable[Proposal]) -> Change:
        """« Pas cet événement »: never proposed again (a public holiday: its category,
        its node made if need be). One operation."""
        proposed = list(proposed)
        if not proposed:
            return Change("", None)
        with self.engine.operation("Pas cet événement", self.author) as op:
            for p in proposed:
                node = self._made(p.subject) if p.by in MADE else p.subject
                self.engine.link(REJECTED, p.element.id, node)
        return Change("", op)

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
                else self.new_subject(name)
            for element in dict.fromkeys(elements):
                self.engine.link(TAGGED, element, event_id)
        return Change(event_id, op)

    def split(self, first: Iterable[str], second: Iterable[str], before: str, after: str,
              event_id: str | None = None) -> Change:
        """An episode cut in two (core/episodes): the event it was (``event_id``,
        renamed ``before``; else a new one) holds the ``first`` photos, the
        ``second`` leave it for a new event ``after``; categories guessed from
        the names. One operation."""
        before, after = before.strip(), after.strip()
        if not before or not after:
            raise ValueError("both parts of a cut are named")
        first, second = list(dict.fromkeys(first)), set(second)

        def made(name: str) -> str:
            category = self.vocabulary.guess(name)
            return self.engine.create("Subject", {"name": name}, parent=self._made(category)) \
                if category is not None else self.new_subject(name)

        with self.engine.operation(f"Couper « {before} »", self.author) as op:
            if event_id is None:
                event_id = made(before)
                there: set[str] = set()
            else:
                obj = self.engine.get(event_id)
                if obj.attributes.get("name") != before:
                    self.engine.update(event_id, {"name": before}, expected_rev=obj.rev)
                for node in self.below(event_id):
                    for link in self.engine.links(TAGGED, target=node):
                        if link.source in second:
                            self.engine.unlink(link.id)
                there = set(self.tagged(event_id))
            for element in first:
                if element not in there:
                    self.engine.link(TAGGED, element, event_id)
            new = made(after)
            for element in second:
                self.engine.link(TAGGED, element, new)
        return Change(new, op)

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
        return [e for e in library.elements() if e.kind in SHOT and e.id not in said]

    def elements(self, library: Library) -> list:
        events = library.events
        proposed = events.proposals(library)
        if self.event:
            here = events.below(self.event)
            said = library.elements_of(events.tagged_below(self.event))
            there = {e.id for e in said}
            maybe = [p.element for p in proposed.values() if p.subject in here and p.element.id not in there]
            return by_outings(self.memo, said, maybe, library, {})
        return by_outings(self.memo, self.unsaid(library), [], library, proposed)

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
