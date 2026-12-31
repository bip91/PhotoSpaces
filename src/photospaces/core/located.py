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

TOLD = 0.8  # How likely a place told by coordinates is.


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
        found = self._by_outing(library)
        self._as_told(library, found)
        return found

    def _as_told(self, library: Library, found: dict[str, Proposal]) -> None:
        """A photo whose medium says where it was taken (« Cancale », from its coordinates):
        the place the person said of the photos of its outing taken there too (« Chez Mamie »),
        else that one, to be made if it is not here. Surer than its outing alone."""
        told = {library.get(path): (name, access.says_by) for access in library.accesses.values()
                for path, name in access.places_told().items()}
        told.pop(None, None)
        if not told:
            return
        places = library.places
        located, rejected = places.located(), places.rejected()
        near: dict[str, Counter] = {}  # By photo: what was said around it, at the same place told.
        for outing in library.outings():
            there: dict[str, Counter] = {}
            for e in outing.elements:
                if e in told:
                    near[e.id] = counts = there.setdefault(told[e][0], Counter())
                    if e.id in located:
                        counts[located[e.id]] += 1
        known = {name: places.named(name) for name, _ in told.values()}
        for e, (name, by) in told.items():
            if e.id in located:
                continue
            found.pop(e.id, None)
            refused, counts = rejected.get(e.id, ()), near.get(e.id, Counter())
            said = next(((p, n) for p, n in counts.most_common() if p not in refused), None)
            place = known[name]
            if said is not None:
                found[e.id] = Proposal(e, said[0], places.title(said[0]), round(said[1] / counts.total(), 3), BY_OUTING)
            elif place is None:
                found[e.id] = Proposal(e, "", name, TOLD, by)
            elif place.id not in refused:
                found[e.id] = Proposal(e, place.id, places.title(place.id), TOLD, by)

    def subject_confirmed(self, library: Library, proposal: Proposal) -> str:
        """A place told may be still to make."""
        return proposal.subject or library.places.made(proposal.name, None)

    subject_denied = subject_confirmed  # To hold the refusal; without a photo, it is not shown.

    def _by_outing(self, library: Library) -> dict[str, Proposal]:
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
