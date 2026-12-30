"""What it was taken during: the traits ``Datable`` (any photo or video) and
``Happened`` (once said). The events themselves, their tree, their people,
are core/events.

No Qt.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import date, timedelta
from functools import lru_cache
from typing import TYPE_CHECKING

from photospaces.engine import Field
from photospaces.engine.model import verb

from .collections import Change
from .parameters import AName, ASubject
from .proposals import Proposal
from .related import Relatable, Related

if TYPE_CHECKING:
    from .library import Library

COUNTRY = "FR"  # Whose public holidays are proposed (later: the person's settings).
# What proposes an event (and the version of its rule): the outing a photo is in, the
# period of an event, a public holiday, a person's birthday.
BY_OUTING, BY_PERIOD, BY_HOLIDAY = "outings:1", "dates:1", "holidays:1"
BY_BIRTHDAY = "birthdays:2"  # A photo taken within a week of a person's birthday.
BIRTHDAY_WEEK = 7  # Days before or after (decided 2026-12-20).
TO_MAKE = (BY_HOLIDAY, BY_BIRTHDAY)  # Proposals of an event still to make: their subject is a category's key.
# A public holiday's category (by the name the library ``holidays`` gives it in French).
HOLIDAYS = {"Jour de l'an": "new_year", "Lundi de Pâques": "easter", "Pâques": "easter",
            "Fête nationale": "national_day", "Noël": "christmas"}

ByDay = dict[date, list]  # The photos dated, by day.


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


class Happened(Related):
    """In events, several if need be (a birthday during the holidays)."""

    def __init__(self) -> None:
        super().__init__("Happened", "events", (
            Field("events", "list", data="tag", label="Événement", stored=False,  # Read from the links.
                  words=("evenement", "evenements", "occasion", "fete", "quand")),))


class Datable(Relatable):
    """Taken some day: its date is its own, its event a relation."""

    saying = "Événement"
    denied = "Pas cet événement"

    def __init__(self) -> None:
        super().__init__("Datable", HAPPENED, (
            Field("taken_at", "date", indexed=True, data="date", label="Date",
                  words=("date", "annee", "annees", "an", "mois", "jour")),
            Field("precision")))

    @verb("Événement", ASubject("event", "un événement", "events"))
    def put_in(self, library: Library, objects: list[str], event: str) -> Change:
        """Taken during an event known."""
        return self._related(library, objects, event)

    @verb("Nouvel événement", AName("name", "le nom de l'événement"))
    def put_in_new(self, library: Library, objects: list[str], name: str, category: str | None = None,
                   parent: str | None = None) -> Change:
        """Taken during an event named, made in ``parent``, else under its category (core/events)."""
        return self._related_to_made(library, objects, name, lambda: library.events.made(name, category, parent))

    # -- what is proposed: from the surest to the least --------------------------------------

    def proposals(self, library: Library) -> dict[str, Proposal]:
        """One event at most by photo: the one most of its outing's photos are
        in; else one whose period it was taken in; else, in no event, a
        birthday, or the public holiday it was taken on (events to make).
        Never one it is in, nor one said not to be."""
        photos: ByDay = {}  # Periods, birthdays and holidays go day by day, then to that day's photos.
        for outing in library.outings():
            for e in outing.elements:
                photos.setdefault(e.taken_at.date(), []).append(e)
        found: dict[str, Proposal] = {}
        if library.events.said():
            self._by_outing(library, found)
            self._by_period(library, photos, found)
        holidays = holidays_of(day.year for day in photos)
        self._by_birthday(library, photos, holidays, found)
        self._by_holiday(library, photos, holidays, found)
        return found

    def _by_outing(self, library: Library, found: dict[str, Proposal]) -> None:
        events = library.events
        said, rejected = events.said(), events.rejected()
        for outing in library.outings():
            counts = Counter(n for e in outing.elements for n in said.get(e.id, ()))
            if not counts:
                continue
            size, ranked = len(outing.elements), [(ev, events.title(ev), n) for ev, n in counts.most_common()]
            for e in outing.elements:
                mine, refused = said.get(e.id, ()), rejected.get(e.id, ())
                event, title, n = ranked[0] if not mine and not refused else next(  # The first, for most of them.
                    (r for r in ranked if r[0] not in mine and r[0] not in refused), (None, "", 0))
                if event is not None:
                    found[e.id] = Proposal(e, event, title, round(n / size, 3), BY_OUTING)

    def _by_period(self, library: Library, photos: ByDay, found: dict[str, Proposal]) -> None:
        """The shortest event first."""
        events = library.events
        said, rejected = events.said(), events.rejected()
        on_day: dict[date, list[tuple[str, str]]] = {}  # The events whose period holds it.
        for _, (start, end), event in sorted(events.periods(library)):
            title = events.title(event)
            for k in range((end - start).days + 1):
                on_day.setdefault(start + timedelta(days=k), []).append((event, title))
        for day, candidates in on_day.items():
            for e in photos.get(day, ()):
                if e.id in found:
                    continue
                mine, refused = said.get(e.id, ()), rejected.get(e.id, ())
                event, title = next((c for c in candidates if c[0] not in mine and c[0] not in refused), (None, ""))
                if event is not None:
                    found[e.id] = Proposal(e, event, title, 0.5, BY_PERIOD)

    def _by_birthday(self, library: Library, photos: ByDay, holidays: dict[date, str],
                     found: dict[str, Proposal]) -> None:
        """« Anniversaire de Lucie 2024 », for photos in no event: the nearest within
        a week before or after (the party is often the weekend around it); a public
        holiday wins over a birthday that is not that very day."""
        events, people = library.events, library.people
        by_day: dict[tuple[int, int], list[tuple[str, date]]] = {}
        for person, born in events.births().items():
            if people.get(person) is not None:
                by_day.setdefault((born.month, born.day), []).append((person, born))
        if not by_day:
            return
        said, refused = events.said(), self._refused_kinds(library)
        shifts = sorted(range(-BIRTHDAY_WEEK, BIRTHDAY_WEEK + 1), key=lambda k: (abs(k), -k))
        for day, taken in photos.items():
            for shift in shifts:
                if shift and day in holidays:
                    break
                birthday = day - timedelta(days=shift)  # The day it falls on, that year.
                person = next((p for p, born in by_day.get((birthday.month, birthday.day), ())
                               if birthday.year > born.year), None)
                if person is None:
                    continue
                name = f"Anniversaire de {people.get(person).name} {birthday.year}"
                score = round(0.4 * (1 - abs(shift) / (BIRTHDAY_WEEK + 1)), 3)
                for e in taken:
                    if e.id not in found and e.id not in said and "birthday" not in refused.get(e.id, ()):
                        found[e.id] = Proposal(e, "birthday", name, score, BY_BIRTHDAY, about=person)
                break

    def _by_holiday(self, library: Library, photos: ByDay, holidays: dict[date, str],
                    found: dict[str, Proposal]) -> None:
        """« Fête nationale 2024 », for photos in no event."""
        said, refused = library.events.said(), self._refused_kinds(library)
        for day, name in holidays.items():
            key = HOLIDAYS.get(name, "public_holiday")
            for e in photos.get(day, ()):
                if e.id not in found and e.id not in said and key not in refused.get(e.id, ()):
                    found[e.id] = Proposal(e, key, f"{name} {day.year}", 0.4, BY_HOLIDAY)

    def _refused_kinds(self, library: Library) -> dict[str, set[str]]:
        """The categories said not to be a photo's, by their key."""
        events = library.events
        return {e: {events.get(n).key for n in nodes} for e, nodes in events.rejected().items()}

    # -- an event proposed may be still to make ------------------------------------------------

    def subject_confirmed(self, library: Library, proposal: Proposal) -> str:
        if proposal.by not in TO_MAKE:
            return proposal.subject
        return library.events.made_once(proposal.name, proposal.subject, proposal.about)

    def subject_denied(self, library: Library, proposal: Proposal) -> str:
        """Of an event still to make: its category."""
        if proposal.by not in TO_MAKE:
            return proposal.subject
        return library.events.made_category(proposal.subject)


HAPPENED = Happened()
DATABLE = Datable()
