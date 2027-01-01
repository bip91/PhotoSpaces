"""The best photo of some (decided 2026-12-27): the photo of an episode's
cell (core/episodes, docs/maquette/Resume.html).

The best photo is the one with the most stars; then the one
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

from .elements import Element, Kind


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

    def tags(self, element: Element) -> int:
        """How many things have been said of it."""
        return self._tags().get(element.id, 0)

    def signs(self) -> dict[str, tuple[int, int]]:
        """The elements with stars or tags, by id: (stars, tags)."""
        stars, tags = self.library.ratings(), self._tags()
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
        signed, moments, nowhere, nothing, photo = self.signs(), self._moments(), (0, 0.0), (0, 0), Kind.PHOTO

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
