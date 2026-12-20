"""Places (docs/05, « Les lieux »; « Lieux » of the tab « Étiquettes »).

A place is a subject, not an attribute of the photo: a node under « Lieux »
(the node that carries the role « Lieu »: its nodes get the trait Place, the
photos linked to them the trait Located). The base is sparse: a country,
its region, its county, its town, then the person's own places (« chez
Mamie », « Fort National »), which may hold others; a node is made only
when first used. « Lieu : Bretagne » finds the whole subtree.

The gesture: check photos (most often an outing: « À localiser » shows the
photos not located yet by outing, core/outings), then « Localiser… »: a
place known, or a new name. A photo is in one place: locating it again
moves it. One operation each, undone by ``engine.undo``.

No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .attributes import day_title
from .collections import Change
from .outings import outings
from .tags import TAGGED, Subject, TagKind
from .views import BaseSource

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library

LEVELS = ("country", "region", "county", "town")  # The base's levels; none: the person's own place.


@dataclass(frozen=True)
class Place(Subject):
    parent: str | None = None  # The place it is in (None: right under « Lieux »).
    level: str = ""


class PlaceStore(TagKind):
    """The subtree « Lieux »: the places, as the universe holds them."""

    key = "places"
    label = "Lieux"
    role = "Lieu"
    root_name = "Lieux"
    opens_by_click = True
    ready_alone = True  # Offered in the tab without a recogniser: the person locates.

    def _subject(self, node_id: str, attributes: dict) -> Place:
        parent = self.engine.subjects[node_id].parent
        return Place(node_id, attributes.get("name", ""), self._key(attributes),
                     parent if parent != self.root() else None, attributes.get("level", ""))

    def first_source(self, recogniser=None):
        return PlacesSource(None, "À localiser")

    def column(self, library: Library, recogniser=None) -> list:
        return places_column(library)

    def children(self, place_id: str | None) -> list[Place]:
        """The places right in a place (None: at the top)."""
        return [p for p in self if p.parent == place_id]

    def chain(self, place_id: str) -> list[Place]:
        """The place and those it is in, from the top: « France, Bretagne, Cancale »."""
        found, place = [], self.get(place_id)
        while place is not None:
            found.insert(0, place)
            place = self.get(place.parent) if place.parent else None
        return found

    def title(self, place_id: str) -> str:
        """« Cancale (Bretagne) »: its name, and the place it is in."""
        place = self.get(place_id)
        if place is None:
            return ""
        above = self.get(place.parent) if place.parent else None
        return f"{place.name} ({above.name})" if above is not None else place.name

    def located(self) -> dict[str, str]:
        """Every photo located: element → its place."""
        root = self.root()
        if root is None:
            return {}
        nodes = self.engine.descendants(root)
        return {link.source: link.target for link in self.engine.links(TAGGED) if link.target in nodes}

    def _place(self, name: str, parent: str | None, level: str = "", **more) -> str:
        """The place ``name`` in ``parent``: the one there, or a new one (in the operation)."""
        folded = name.strip().casefold()
        found = next((p for p in self.children(parent) if p.name.casefold() == folded), None)
        if found is not None:
            return found.id
        attributes = {"name": name.strip(), "level": level or None, **more}
        if parent is None:
            return self._new(name.strip(), {k: v for k, v in attributes.items() if k != "name"})
        return self.engine.create("Subject", attributes, parent=parent)

    def locate(self, elements: Iterable[str], place_id: str | None = None, name: str = "",
               parent: str | None = None, by: str | None = None) -> Change:
        """These photos were taken at ``place_id``, or at a new place ``name``
        (in ``parent``, else at the top). A photo is in one place: the one it
        was in goes. One operation."""
        elements = list(dict.fromkeys(elements))
        located = self.located()
        if place_id is not None and all(located.get(e) == place_id for e in elements):
            return Change(place_id, None)
        what = name.strip() or (self.get(place_id).name if place_id else "")
        with self.engine.operation(f"Localiser : {what}", self.author) as op:
            if place_id is None:
                place_id = self._place(name, parent)
            for element in elements:
                if located.get(element) == place_id:
                    continue
                if element in located:
                    for link in self.engine.links(TAGGED, source=element, target=located[element]):
                        self.engine.unlink(link.id)
                self.engine.link(TAGGED, element, place_id, {"by": by} if by else None)
        return Change(place_id, op)

    def unlocate(self, elements: Iterable[str]) -> Change:
        """« Pas ici »: where these photos were taken is no longer said."""
        located, wanted = self.located(), set(elements)
        links = [link.id for e in wanted if e in located
                 for link in self.engine.links(TAGGED, source=e, target=located[e])]
        if not links:
            return Change("", None)
        with self.engine.operation("Retirer le lieu", self.author) as op:
            for link in links:
                self.engine.unlink(link)
        return Change("", op)


def outing_title(outing) -> str:
    """« Dimanche 14 juillet 2024, 9 h 05 – 17 h 30 · NIKON Z 5 »."""
    start, end = outing.start, outing.end
    hours = f"{start.hour} h {start:%M}" if start == end else f"{start.hour} h {start:%M} – {end.hour} h {end:%M}"
    if start.date() != end.date():
        hours = f"jusqu'au {end.day}, {end.hour} h {end:%M}"
    said = f"{day_title(start.date())}, {hours}"
    return f"{said} · {outing.camera}" if outing.camera else said


@dataclass(frozen=True)
class PlacesSource(BaseSource):
    """Photos, as the tab « Étiquettes » shows them for places: ``place``
    None, those not located yet (« À localiser »); a place, its photos and
    those of every place in it. By outing, the latest first."""

    place: str | None = None
    label: str = "À localiser"
    container = "Subject"
    keeps_order = True

    @property
    def key(self) -> str:
        return f"place:{self.place}" if self.place else "places:unlocated"

    def tag(self, library: Library) -> str | None:
        return f"Lieu : {self.label}" if self.place else "À localiser"

    def empty_text(self, library: Library) -> str:
        if self.place:
            return "Aucune photo ici."
        return "Toutes les photos sont localisées."

    def as_rule(self, library: Library, query) -> None:
        return None

    def _photos(self, library: Library) -> list:
        places = library.places
        if self.place:
            return library.elements_of(places.tagged_below(self.place))
        located = places.located()
        return [e for e in library.elements() if e.kind.value in ("photo", "video") and e.id not in located]

    def elements(self, library: Library) -> list:
        photos = self._photos(library)
        found = [e for o in reversed(outings(photos, library.cameras.offsets())) for e in o.elements]
        dated = {e.path for e in found}
        return found + [e for e in library.in_date_order(photos) if e.path not in dated]

    def groups(self, members: list) -> list[Group]:
        """By outing; the photos without a capture date last, together."""
        from .attributes import Group
        index = {}
        for o in outings(members):
            for e in o.elements:
                index[e.path] = o
        found, run, current = [], [], object()
        for e in members + [None]:
            outing = index.get(e.path) if e is not None else None
            if run and (e is None or outing is not current):
                title = outing_title(current) if current is not None else "Sans date de prise de vue"
                found.append(Group(title, list(run), lambda v: (None, v)))
                run = []
            if e is not None:
                run.append(e)
                current = outing
        return found


def places_column(library: Library) -> list:
    """The column of the page « Étiquettes », type « Lieux »: the photos to
    locate, then the tree of places, each with the photos of its branch."""
    from .containers import Entry, Section
    places = library.places
    counted: dict[str, set] = {}
    for element, place in places.located().items():
        for p in places.chain(place):
            counted.setdefault(p.id, set()).add(element)

    def entry(place: Place) -> Entry:
        children = sorted((entry(c) for c in places.children(place.id) if counted.get(c.id)),
                          key=lambda e: (-e.count, e.sort))
        return Entry(f"place:{place.id}", place.name, PlacesSource(place.id, place.name),
                     len(counted[place.id]), sort=place.name.casefold(), icon="place",
                     tooltip=f"Les photos prises à {place.name}", children=tuple(children))
    roots = sorted((entry(p) for p in places.children(None) if counted.get(p.id)),
                   key=lambda e: (-e.count, e.sort))
    unlocated = PlacesSource(None, "À localiser")
    top = [Entry("places:unlocated", "À localiser", unlocated, len(unlocated._photos(library)), icon="place",
                 tooltip="Les photos dont on n'a pas encore dit où elles ont été prises, par sortie")]
    return [(Section("places-top", ""), top),
            (Section("places", "Lieux", "Cochez des photos, puis « Localiser… » : le lieu vient ici."), roots)]
