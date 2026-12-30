"""The episodes (docs/maquette/Resume.html, decided 2026-12-27): a trip, a
party, a day at the sea, one cell each, to find a memory by what it was,
not by the calendar. They replace « the best of each month ».

Measured on a real library (2 108 dated photos, 2026-12-27): what the
photos look like does not tell episodes apart (a classifier sees the
genre, the sea, a bird, not the place: two different days at the sea are
as alike as two halves of one outing), the person's folders did but
only because she had no such tool. What she said does: an episode is
first what she tagged, then time.

- The outings (core/outings) of every camera together, those overlapping in
  time as one run.
- An event she named decides: runs with the same event are one episode, two
  different events two; a run without one, on the same or the next day,
  joins an event's episode (a place does not cut it: a monument visited is
  within the trip).
- Two places said cut, unless one is within the other (« Batería
  (Carthagène) » is in Carthagène); the same place joins over a week.
- Home (the place said on the most days) is the everyday: its runs never
  chain from one day to the next.
- Otherwise the same or the next calendar day; one empty day between two
  busy runs (a day without photos within a trip).
- People do not cut (the family is everywhere).

A small episode (under ``SMALL`` photos), or a day at home under ``BUSY``,
goes into the everyday of its quarter (« Au fil des jours »); photos with no
capture date into « Sans date ».

What the person says on a cell (``name``, ``cut``, ``join``) makes or
extends an event, which then decides: finding and filing are one gesture.

All of it is computed, nothing kept in the universe but those events. No Qt.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .collections import Change
from .elements import Element
from .happened import DATABLE, HAPPENED
from .subjects import NAMED
from .outings import among
from .search import MONTHS_FR, DateCriterion

SMALL = 5  # Fewer photos: the everyday of the quarter.
BUSY = 10  # As many: a busy run (one empty day allowed between two), a day at home that is an episode.
SAME_PLACE = timedelta(days=7)  # The same place said joins runs as far apart.
CROWDED = 30  # More episodes in a year: its band cut by quarter, then by month.
HOME_DAYS = 3  # Home is said on at least as many days.

@dataclass(eq=False)
class Run:
    """Photos taken in one go, every camera together (overlapping outings)."""

    start: datetime
    end: datetime
    elements: list[Element]
    events: frozenset = frozenset()  # Ids of the events said of its photos.
    place: str | None = None  # The place said of most of its photos.


WEEKDAYS = ("Lun.", "Mar.", "Mer.", "Jeu.", "Ven.", "Sam.", "Dim.")
MONTHS_SHORT = ("janv.", "févr.", "mars", "avril", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
QUARTERS_SHORT = ("Janv. – mars", "Avril – juin", "Juil. – sept.", "Oct. – déc.")


class Cell:
    """One cell of the episodes: its photos in date order, the runs they
    came in. Each kind says its days, its title, its period, its place among
    the bands, and whether the person's gestures (name, cut, join) apply."""

    gestures = False  # Name, cut, join: only an episode.

    def __init__(self, runs: list[Run] | None = None, elements: list[Element] | None = None) -> None:
        self.runs: list[Run] = runs if runs is not None else []
        self.elements: list[Element] = elements if elements is not None else []

    @property
    def start(self) -> datetime | None:
        return self.runs[0].start if self.runs else None

    @property
    def end(self) -> datetime | None:
        return self.runs[-1].end if self.runs else None

    @property
    def days(self) -> tuple[date, date] | None:
        """Its first and last days (None: no date)."""
        return (self.start.date(), self.end.date()) if self.runs else None

    def condition(self) -> DateCriterion | None:
        """The filter that opens it: its period (None: no date)."""
        days = self.days
        return DateCriterion(days[0], days[1], period_text(*days), "Date") if days else None

    @property
    def year(self) -> int | None:
        """The year of its band (None: « Sans date », last)."""
        return self.start.year

    @property
    def quarter(self) -> int:
        return (self.start.month - 1) // 3 + 1

    @property
    def month(self) -> int:
        return self.start.month

    def period(self) -> str:
        """Under it, in its year's band: « 11 – 15 févr. », « Sam. 17 févr. »."""
        first, last = self.days

        def day(d: date) -> str:
            return "1er" if d.day == 1 else str(d.day)
        if first == last:
            return f"{WEEKDAYS[first.weekday()]} {day(first)} {MONTHS_SHORT[first.month - 1]}"
        if (first.year, first.month) == (last.year, last.month):
            return f"{day(first)} – {day(last)} {MONTHS_SHORT[last.month - 1]}"
        return f"{day(first)} {MONTHS_SHORT[first.month - 1]} – {day(last)} {MONTHS_SHORT[last.month - 1]}"

    def title(self, library) -> str:
        """What it is, in words (empty: nothing said)."""
        return ""


class Episode(Cell):
    """A trip, a party, an outing: its runs; ``event``, the event it is
    (said of its photos), ``place``, the place said of most of them."""

    gestures = True

    def __init__(self, runs: list[Run], event: str | None = None, place: str | None = None) -> None:
        super().__init__(runs)
        self.event, self.place = event, place

    def title(self, library) -> str:
        """Its event, else its place, else nothing said."""
        if self.event is not None and (event := library.events.get(self.event)) is not None:
            return event.name
        return library.places.title(self.place) if self.place is not None else ""


class Everyday(Cell):
    """« Au fil des jours »: the small outings of a quarter."""

    def __init__(self, quarter: tuple[int, int]) -> None:
        super().__init__()
        self._year, self._quarter = quarter  # (year, 1..4)

    @property
    def days(self) -> tuple[date, date]:
        year, q = self._year, self._quarter
        first = date(year, 3 * q - 2, 1)
        last = date(year + (q == 4), 1 if q == 4 else 3 * q + 1, 1) - timedelta(days=1)
        return first, last

    @property
    def year(self) -> int:
        return self._year

    @property
    def quarter(self) -> int:
        return self._quarter

    def period(self) -> str:
        return QUARTERS_SHORT[self._quarter - 1]

    def title(self, library) -> str:
        return "Au fil des jours"


class Undated(Cell):
    """« Sans date »: the photos with no capture date, last; no period to open."""

    @property
    def days(self) -> None:
        return None

    @property
    def year(self) -> None:
        return None

    def period(self) -> str:
        return "Sans date de prise de vue"

    def title(self, library) -> str:
        return "Sans date"


@dataclass(eq=False)
class Band:
    """A band of the grid: a year, or a part of a crowded one."""

    title: str
    episodes: list[Cell]

    @property
    def count(self) -> int:
        return sum(len(e.elements) for e in self.episodes)


def period_text(first: date, last: date) -> str:
    """« 11 – 15 février 2024 », « 30 mars – 2 avril 2025 », « 11 février 2024 »."""
    def day(d: date) -> str:
        return "1er" if d.day == 1 else str(d.day)
    if first == last:
        return f"{day(first)} {MONTHS_FR[first.month - 1]} {first.year}"
    if (first.year, first.month) == (last.year, last.month):
        return f"{day(first)} – {day(last)} {MONTHS_FR[last.month - 1]} {last.year}"
    if first.year == last.year:
        return f"{day(first)} {MONTHS_FR[first.month - 1]} – {day(last)} {MONTHS_FR[last.month - 1]} {last.year}"
    return f"{period_text(first, first)} – {period_text(last, last)}"


QUARTERS = ("Janvier – mars", "Avril – juin", "Juillet – septembre", "Octobre – décembre")


class Episodes:
    """The episodes of some elements, as the library knows them
    (``Library.episodes``); what the person says of them."""

    def __init__(self, library) -> None:
        self.library = library
        self._home = (None, None)  # (state, the home place's id)
        self._kept = (None, [])  # (state, the cells): they do not change with a star.

    # -- what was said ---------------------------------------------------------------

    def home(self) -> str | None:
        """The place said on the most days (at least ``HOME_DAYS``)."""
        library = self.library
        state = (library.engine.link_changes, library.generation)
        if self._home[0] != state:
            located = library.places.located()
            days: dict[str, set] = {}
            for e in library.elements():
                place = located.get(e.id)
                if place is not None and e.taken_at is not None:
                    days.setdefault(place, set()).add(e.taken_at.date())
            best = max(days, key=lambda p: (len(days[p]), p), default=None)
            self._home = (state, best if best is not None and len(days[best]) >= HOME_DAYS else None)
        return self._home[1]

    def _within(self):
        """Whether two places are the same for an episode: one within the
        other, or both in a place that is not home."""
        places, home, chains = self.library.places, self.home(), {}

        def chain(p: str) -> tuple:
            if p not in chains:
                chains[p] = tuple(x.id for x in places.chain(p))
            return chains[p]

        def same(a: str, b: str) -> bool:
            ca, cb = chain(a), chain(b)
            return a == b or a in cb or b in ca or bool((set(ca[1:]) & set(cb[1:])) - {home})
        return same

    # -- the episodes ------------------------------------------------------------------

    def runs(self, elements: Sequence[Element]) -> list[Run]:
        """These elements by run: their outings (as the library's cut
        them), those overlapping in time as one, with what was said."""
        library = self.library
        located, said = library.places.located(), library.events.said()
        runs: list[Run] = []
        for o in among(library.outings(), elements, library.cameras.offsets()):
            if runs and o.start <= runs[-1].end:
                last = runs[-1]
                last.end, last.elements = max(last.end, o.end), last.elements + list(o.elements)
            else:
                runs.append(Run(o.start, o.end, list(o.elements)))
        for run in runs:
            run.elements.sort(key=lambda e: e.sort_key)
            run.events = frozenset(t for e in run.elements for t in said.get(e.id, ()))
            places = Counter(filter(None, (located.get(e.id) for e in run.elements)))
            run.place = places.most_common(1)[0][0] if places else None
        return runs

    def of(self, elements: Sequence[Element]) -> list[Cell]:
        """The cells of these elements, in time order: the episodes, the
        everyday of each quarter among them (at its first photo), then
        « Sans date »."""
        library = self.library
        state = (library.engine.link_changes, library.outings(), tuple(map(id, elements)))
        if self._kept[0] != state:
            self._kept = (state, self._made(elements))
        return self._kept[1]

    def _made(self, elements: Sequence[Element]) -> list[Cell]:
        home, same = self.home(), self._within()
        found: list[Episode] = []
        for run in self.runs(elements):
            if found and _joins(found[-1], run, home, same):
                last = found[-1]
                last.runs.append(run)
                last.event = last.event or _one(run.events)
                last.place = last.place or run.place
            else:
                found.append(Episode([run], event=_one(run.events), place=run.place))
        cells: list[Cell] = []
        daily: dict[tuple[int, int], Everyday] = {}
        for episode in found:
            episode.elements = [e for run in episode.runs for e in run.elements]
            size, start = len(episode.elements), episode.start
            ordinary = episode.event is None and (
                size < SMALL or (episode.place == home and home is not None and size < BUSY))
            if not ordinary:
                cells.append(episode)
                continue
            quarter = (start.year, (start.month - 1) // 3 + 1)
            if quarter not in daily:
                daily[quarter] = Everyday(quarter)
                cells.append(daily[quarter])
            daily[quarter].runs.extend(episode.runs)
            daily[quarter].elements.extend(episode.elements)
        undated = [e for e in elements if e.taken_at is None]
        if undated:
            cells.append(Undated(elements=list(undated)))
        return cells

    # -- the bands ----------------------------------------------------------------------

    @staticmethod
    def bands(cells: list[Cell]) -> list[Band]:
        """A band per year; a year of more than ``CROWDED`` cells cut by
        quarter, a quarter still crowded by month; « Sans date » last."""
        bands: list[Band] = []
        years: dict[int | None, list[Cell]] = {}
        for cell in cells:
            years.setdefault(cell.year, []).append(cell)
        undated = years.pop(None, [])
        for year, these in years.items():
            if len(these) <= CROWDED:
                bands.append(Band(str(year), these))
                continue
            quarters: dict[int, list[Cell]] = {}
            for cell in these:
                quarters.setdefault(cell.quarter, []).append(cell)
            for q, part in quarters.items():
                if len(part) <= CROWDED:
                    bands.append(Band(f"{QUARTERS[q - 1]} {year}", part))
                    continue
                months: dict[int, list[Cell]] = {}
                for cell in part:
                    months.setdefault(cell.month, []).append(cell)
                bands += [Band(f"{MONTHS_FR[m - 1].capitalize()} {year}", c) for m, c in months.items()]
        if undated:
            bands.append(Band("Sans date", undated))
        return bands

    # -- what the person says, one operation each ---------------------------------------------

    def name(self, episode: Episode, name: str):
        """« Nommer cet épisode… »: its event renamed, or a new one with all
        its photos (its category guessed from the name)."""
        events = self.library.events
        if episode.event is not None:
            return NAMED.rename(self.library, [episode.event], name)
        return DATABLE.put_in_new(self.library, [e.id for e in episode.elements], name, events.vocabulary.guess(name))

    def join(self, first: Episode, second: Episode, name: str | None = None):
        """« Rattacher »: the two (in time order) one episode, the event of the
        first (or the second's) taking the other's photos; a new event
        ``name`` when neither is one."""
        events = self.library.events
        ids = [e.id for e in first.elements + second.elements]
        event = first.event or second.event
        if event is not None:
            return DATABLE.put_in(self.library, ids, event)
        if not name:
            raise ValueError("an episode joined to another with no event needs a name")
        return DATABLE.put_in_new(self.library, ids, name, events.vocabulary.guess(name))

    def cut(self, episode: Episode, at: int, before: str, after: str):
        """« Couper… »: its runs before ``at`` and from ``at`` two episodes, two
        events: the one it was keeps the first part (renamed ``before``),
        the second part leaves it for a new event ``after``. One operation."""
        if not 0 < at < len(episode.runs):
            raise ValueError("a cut falls between two runs")
        before, after = before.strip(), after.strip()
        if not before or not after:
            raise ValueError("both parts of a cut are named")
        library, events, event = self.library, self.library.events, episode.event
        first, second = ([e.id for r in runs for e in r.elements] for runs in (episode.runs[:at], episode.runs[at:]))
        with library.engine.operation(f"Couper « {before} »", library.author) as op:
            if event is None:
                event = events.made(before, events.vocabulary.guess(before))
            else:
                library.engine.update(event, {"name": before}, expected_rev=None)
                HAPPENED.unlink(library, HAPPENED.links_within(library, second, event))
            HAPPENED.relate(library, first, event)
            new = events.made(after, events.vocabulary.guess(after))
            HAPPENED.relate(library, second, new)
        return Change(new, op)


def _one(events: frozenset) -> str | None:
    return min(events) if events else None


def _joins(episode: Episode, run: Run, home: str | None, same) -> bool:
    """Whether the run goes on the episode before it (the rules above)."""
    last = episode.runs[-1]
    days = (run.start.date() - last.end.date()).days
    said = frozenset().union(*(r.events for r in episode.runs))
    if run.events and said:
        return bool(run.events & said)  # Events said decide.
    if home is not None and (run.place == home or last.place == home):
        return False  # At home: the everyday, day by day.
    if (run.events or said) and days <= 1:
        return True  # An event takes its neighbours.
    place = episode.place
    if run.place and place:
        return same(run.place, place) and run.start - last.end <= SAME_PLACE
    if days <= 1:
        return True
    # One empty day between two busy days (the photos of the whole day before, not its last run).
    day = last.end.date()
    before = sum(len(r.elements) for r in episode.runs if r.end.date() == day)
    return days == 2 and len(run.elements) >= BUSY and before >= BUSY
