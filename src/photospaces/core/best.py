"""« Les meilleures » (docs/maquette/Resume.html, decided 2026-12-27): a view
summed up, one photo per month of each year, or per day of each month, to
find a period at a glance; a click on a cell goes down a level.

The best photo of a period is the one with the most stars; then the one
with the most tags (people, place, events, objects, albums); then a version
before its original; then one a camera took (a screenshot, a scan, a
document has none: ~/Images without stars summed up by them); then one from
the middle of the biggest outing (the moment one photographed most, often the event). The
earliest when all is equal: always the same until something changes. Our
own rating of photos will come later.

All of it is computed, nothing is kept in the universe."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from itertools import chain

from .attributes import Group, Grouping, grouping
from .elements import Element, Kind

BELOW = {"year": "month", "month": "day"}  # The level of a cell, by the level of its band.


class Cell:
    """A period of a band (a month of a year, a day of a month): ``group``
    (its value, condition, title, elements), its best photo and what it was
    (the place or event most present, or ""), both made when asked: a
    library of 50 000 photos by month has 13 000 days, few of them shown."""

    __slots__ = ("group", "_best", "_caption", "_pick", "_say")

    def __init__(self, group: Group, pick: Callable[[list], Element], say: Callable[[list], str]) -> None:
        self.group, self._pick, self._say = group, pick, say
        self._best = self._caption = None

    @property
    def elements(self) -> list[Element]:
        return self.group.elements

    @property
    def best(self) -> Element:
        if self._best is None:
            self._best = self._pick(self.group.elements)
        return self._best

    @property
    def caption(self) -> str:
        if self._caption is None:
            self._caption = self._say(self.group.elements)
        return self._caption

    def __repr__(self) -> str:
        return f"Cell({self.group.value!r}, {len(self.group.elements)} elements)"


def summed_up(band: Grouping) -> bool:
    """Whether a band of this grouping can be summed up (by year, by month)."""
    return band.level.key in BELOW


def cell_grouping(band: Grouping) -> Grouping:
    """The grouping of the cells of a band: months for a year, days for a month."""
    return grouping(band.attribute.key, BELOW[band.level.key])


class Best:
    """What says which photo is best, for the whole library (``Library.best``),
    kept until the universe, the elements or a camera's clock change."""

    def __init__(self, library) -> None:
        self.library = library
        self._signs = (None, {})  # (universe's changes, (stars, tags) by id)
        self._tagged = (None, Counter())  # (link changes, tags by id)
        self._outings = (None, {})  # (the library's outings, place by id(element))

    # -- the signs ---------------------------------------------------------------

    def _tags(self) -> Counter:
        """How many tags each element has (people, place, events, objects,
        albums), kept until links change: a star given does not read them again."""
        engine = self.library.engine
        if self._tagged[0] != engine.link_changes:
            from .collections import CONTAINS
            from .tags import TAGGED
            tags = Counter(engine.counted(TAGGED))
            tags.update(engine.counted(CONTAINS, "target"))  # In albums.
            self._tagged = (engine.link_changes, tags)
        return self._tagged[1]

    def _signed(self) -> dict[str, tuple[int, int]]:
        """The elements with stars or tags, by id: (stars, tags)."""
        stars, tags = self.library._ratings(), self._tags()
        if self._signs[0] != self.library.engine.changes:
            self._signs = (self.library.engine.changes, {i: (min(stars.get(i, 0), 3), tags.get(i, 0))
                                   for i in stars.keys() | tags.keys()})
        return self._signs[1]

    def _moments(self) -> dict[int, tuple[int, float]]:
        """For each photo of an outing: its size, and how close the photo is
        to its middle (0 at the middle, negative away from it)."""
        whole = self.library.outings()  # Kept by the library: the same list until a change.
        if self._outings[0] is not whole:
            found = {}
            for outing in whole:
                size, middle = len(outing.elements), (len(outing.elements) - 1) / 2
                for i, element in enumerate(outing.elements):
                    found[id(element)] = (size, -abs(i - middle))
            self._outings = (whole, found)
        return self._outings[1]

    def picker(self) -> Callable[[list[Element]], Element]:
        """What picks the best of some elements (in date order: the earliest
        when equal). Only those with a sign (stars, tags, a version) are
        weighed fully; the outings decide alone when none has any (most
        photos have none: 50 000 by year, 140 → 30 ms)."""
        signed, moments, nowhere, nothing, photo = self._signed(), self._moments(), (0, 0.0), (0, 0), Kind.PHOTO

        def weighed(e: Element) -> tuple:
            return (e.kind is photo, *signed.get(e.id, nothing), bool(e.derived_from), bool(e.camera),
                    *moments.get(id(e), nowhere))

        def guessed(e: Element) -> tuple:
            return (e.kind is photo, bool(e.camera), *moments.get(id(e), nowhere))

        def pick(these: list[Element]) -> Element:
            some = [e for e in these if e.id in signed or e.derived_from]
            if any(e.kind is photo for e in some):  # A photo before a video, whatever its signs.
                return max(some, key=weighed)
            return max(these, key=guessed if not some else weighed)
        return pick

    def of(self, elements: list[Element]) -> Element:
        """The best of these elements (in date order: the earliest when equal)."""
        return self.picker()(elements)

    # -- what a period was ---------------------------------------------------------

    def caption(self, elements: list[Element]) -> str:
        """The event or the place most present among these photos (an event
        when as many), or "" when none is known."""
        library = self.library
        located, said = library.places.located(), library.events.said()
        ids = [e.id for e in elements]
        counts = Counter({("place", p): n for p, n in Counter(filter(None, map(located.get, ids))).items()})
        counts.update(("event", event) for event in chain.from_iterable(filter(None, map(said.get, ids))))
        if not counts:
            return ""
        (kind, subject), _ = max(counts.items(), key=lambda kv: (kv[1], kv[0][0] == "event", kv[0][1]))
        if kind == "event":  # Its name: its category too would be long under a cell.
            return library.events.get(subject).name
        return library.places.title(subject)  # « Cancale (Bretagne) ».

    # -- the cells ------------------------------------------------------------------

    def cells(self, band: Grouping, elements: list[Element]) -> list[Cell]:
        """The cells of one band (the elements of a year or a month, in date
        order): one per month or per day that has photos."""
        picker = None

        def pick(these: list[Element]) -> Element:
            nonlocal picker
            if picker is None:
                picker = self.picker()  # Once for all the cells of the band.
            return picker(these)

        return [Cell(group, pick, self.caption) for group in cell_grouping(band).groups(elements)]
