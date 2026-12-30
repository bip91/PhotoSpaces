"""Where it was taken: the traits ``Locatable`` (any photo or video) and
``Located`` (once said). The places themselves, their tree, are core/places.

No Qt.
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from photospaces.engine import Field, Link
from photospaces.engine.model import verb

from .collections import Change
from .parameters import AName, ASubject
from .proposals import Proposal
from .related import Relatable, Related

if TYPE_CHECKING:
    from .library import Library
    from .online import Candidate

BY_OUTING = "outings:1"  # What proposes a place: the outing a photo is in (and the version of its cutting).


class Located(Related):
    """In one place, and so in those that hold it."""

    def __init__(self) -> None:
        super().__init__("Located", "places", (
            Field("places", "list", data="tag", label="Lieu", stored=False,  # Read from the links.
                  words=("lieu", "lieux", "ou", "endroit", "ville", "pays", "region")),))

    def replaced(self, links: list[Link]) -> list[Link]:
        """One is in one place: located again, it leaves the one it was in."""
        return links


class Locatable(Relatable):
    """Taken somewhere: its coordinates are its own, its place a relation."""

    saying = "Localiser"
    said = "C'est bien ici"
    denied = "Pas ici"

    def __init__(self) -> None:
        super().__init__("Locatable", LOCATED, (Field("latitude", "real"), Field("longitude", "real")))

    @verb("Localiser", ASubject("place", "un lieu", "places"))
    def locate(self, library: Library, objects: list[str], place: str) -> Change:
        """Taken at a place known."""
        return self._related(library, objects, place)

    @verb("Nouveau lieu", AName("name", "le nom du lieu"))
    def locate_new(self, library: Library, objects: list[str], name: str, parent: str | None = None) -> Change:
        """Taken at a place named, made in ``parent`` (else at the top) if it is not there."""
        return self._related_to_made(library, objects, name, lambda: library.places.made(name, parent))

    @verb("Chercher le lieu en ligne", None)
    def locate_found(self, library: Library, objects: list[str], found: Candidate, by: str | None = None) -> Change:
        """Taken at a place found online, put in its place in the base (core/places)."""
        return self._related_to_made(library, objects, found.name, lambda: library.places.made_found(found), by)

    def proposals(self, library: Library) -> dict[str, Proposal]:
        """The place most of its outing's located photos are at, unless said
        not to be there; its score, their share."""
        places = library.places
        located, rejected, found = places.located(), places.rejected(), {}
        if not located:
            return found
        titles: dict[str, str] = {}

        def title(place: str) -> str:
            return titles.get(place) or titles.setdefault(place, places.title(place))
        for outing in library.outings():
            counts = Counter(located[e.id] for e in outing.elements if e.id in located)
            if not counts:
                continue
            total, ranked = sum(counts.values()), counts.most_common()
            first = None  # The outing's choice, for each photo not refused it (most of them).
            for e in outing.elements:
                if e.id in located:
                    continue
                refused = rejected.get(e.id)
                if refused and ranked[0][0] in refused:
                    place, n = next(((p, n) for p, n in ranked if p not in refused), (None, 0))
                    if place is not None:
                        found[e.id] = Proposal(e, place, title(place), round(n / total, 3), BY_OUTING)
                    continue
                if first is None:
                    place, n = ranked[0]
                    first = (place, title(place), round(n / total, 3))
                found[e.id] = Proposal(e, first[0], first[1], first[2], BY_OUTING)
        return found


LOCATED = Located()
LOCATABLE = Locatable()
