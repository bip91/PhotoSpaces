"""Places (docs/05, « Les lieux »; « Lieux » of the tab « Étiquettes »).

A place is a subject, not an attribute of the photo: a node under « Lieux »
(the node that carries the role « Lieu »: its nodes get the trait Place, the
photos linked to them the trait Located). The base is sparse: a country,
its region, its county, its town, then the person's own places (« chez
Mamie », « Fort National »), which may hold others; a node is made only
when first used. « Lieu : Bretagne » finds the whole subtree.

The gesture: check photos (most often an outing: « À localiser » shows the
photos not located yet by outing, core/outings), then « Localiser… »: a
place known, or a new name. What one can say of a photo is its trait's
(core/located: Locatable, Located); here, the tree of the places.

No Qt.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from itertools import groupby
from typing import TYPE_CHECKING

from .attributes import day_title
from .collections import Change
from .outings import among
from .proposals import Proposal
from .elements import SHOT
from .located import LOCATABLE
from .tags import REJECTED, TAGGED, Subject, TagKind
from .topics import WHERE
from .views import BaseSource

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library
    from .online import Candidate

LEVELS = ("country", "region", "county", "town")  # The base's levels; none: the person's own place.


@dataclass(frozen=True)
class Place(Subject):
    parent: str | None = None  # The place it is in (None: right under « Lieux »).
    level: str = ""


class PlaceStore(TagKind):
    """The subtree « Lieux »: the places, as the universe holds them."""

    key = "places"
    topic = WHERE
    label = "Lieux"
    role = "Lieu"
    root_name = "Lieux"
    opens_by_click = True
    ready_alone = True  # Offered in the tab without a recogniser: the person locates.

    def __init__(self, engine, author: str | None = None) -> None:
        super().__init__(engine, author)
        self._proposed: tuple = (None, {})
        self._located: tuple = (None, {})  # Kept until links change (read many times a gesture).
        self._rejected: tuple = (None, {})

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

    def names_said(self, elements: set[str]) -> frozenset[str]:
        """The places these photos are said to be at."""
        located = self.located()
        return frozenset(map(self.title, {located[i] for i in elements & located.keys()}))

    def located(self) -> dict[str, str]:
        """Every photo located: element → its place (kept until links change)."""
        if self._located[0] == self.engine.link_changes:
            return self._located[1]
        root = self.root()
        nodes = self.engine.descendants(root) if root is not None else set()
        found = dict(self.engine.pairs(TAGGED, nodes))
        self._located = (self.engine.link_changes, found)
        return found

    def made(self, name: str, parent: str | None, level: str = "", **more) -> str:
        """The place ``name`` in ``parent``: the one there, or a new one (in the operation)."""
        folded = name.strip().casefold()
        found = next((p for p in self.children(parent) if p.name.casefold() == folded), None)
        if found is not None:
            return found.id
        attributes = {"name": name.strip(), "level": level or None, **more}
        if parent is None:
            return self.new_subject(name.strip(), {k: v for k, v in attributes.items() if k != "name"})
        return self.engine.create("Subject", attributes, parent=parent)

    def by_ref(self, name: str, value: str):
        """The place whose reference ``name`` (« osm », « wikidata ») is ``value``."""
        for place in self:
            node = self.engine.subjects.get(place.id)
            if node is not None and node.attributes.get("refs", {}).get(name) == value:
                return place
        return None

    def row_verbs(self, place_id: str) -> list[tuple[str, str, bool]]:
        """The verbs of a place's line in the column (its « … » menu):
        (key, text, possible now)."""
        place = self.get(place_id)
        if place is None:
            return []
        attributes = self.engine.subjects[place_id].attributes
        has_map = attributes.get("latitude") is not None and attributes.get("longitude") is not None
        return [("wikipedia", "Voir sur Wikipédia", True),
                ("map", "Voir sur la carte", has_map),
                ("rank", "Chercher en ligne pour le ranger…" if not place.level else "Chercher de nouveau en ligne…",
                 True),
                ("rename", "Renommer…", True)]

    def refs_of(self, place_id: str) -> dict:
        node = self.engine.subjects.get(place_id)
        return dict(node.attributes.get("refs", {})) if node is not None else {}

    def coordinates(self, place_id: str) -> tuple[float, float] | None:
        node = self.engine.subjects.get(place_id)
        a = node.attributes if node is not None else {}
        return (a["latitude"], a["longitude"]) if "latitude" in a and "longitude" in a else None

    def made_found(self, found: Candidate, by_hand: Place | None = None) -> str:
        """In an operation: a place found online put in its place in the base,
        the missing levels made (« France › Bretagne › Ille-et-Vilaine ›
        Cancale »), its coordinates and references kept. A place of the same
        name the person made by hand (no level, no reference), or ``by_hand``,
        is taken up: moved there with its photos, not made twice."""
        known = next((p for name, value in found.refs.items() if (p := self.by_ref(name, value))), None)
        if by_hand is None and known is not None:
            return known.id
        folded, parent = found.name.strip().casefold(), None
        by_hand = by_hand or next((p for p in self if p.name.casefold() == folded and not p.level
                                   and not self.engine.subjects[p.id].attributes.get("refs")), None)
        *above, (name, level) = found.chain
        for upper, rank in above:
            parent = self.made(upper, parent, rank)
        more = {"latitude": found.latitude, "longitude": found.longitude, "refs": dict(found.refs) or None}
        more = {k: v for k, v in more.items() if v is not None}
        if by_hand is None:
            return self.made(name, parent, level, **more)
        if by_hand.parent != parent:
            self.engine.move(by_hand.id, parent or self.made_root())
        self.engine.update(by_hand.id, {"level": level or None, **more}, expected_rev=None)
        return by_hand.id

    def rank(self, place_id: str, found: Candidate) -> Change:
        """« Chercher en ligne pour le ranger… »: this place is the one found.
        Found online already, its photos join the place known, and it goes if
        nothing is left of it. One operation."""
        place = self.get(place_id)
        known = next((p for name, value in found.refs.items() if (p := self.by_ref(name, value))), None)
        with self.engine.operation(f"Localiser : {found.name}", self.author) as op:
            if known is None or known.id == place_id:
                return Change(self.made_found(found, place), op)
            for link in self.engine.links(TAGGED, target=place_id):
                self.engine.unlink(link.id)
                self.engine.link(TAGGED, link.source, known.id, link.attributes)
            if not self.children(place_id) and not self.engine.links(REJECTED, target=place_id):
                self.engine.delete(place_id)
        return Change(known.id, op)

    def rejected(self) -> dict[str, set[str]]:
        """« Pas ici »: the places said not to be a photo's (element → places)."""
        if self._rejected[0] == self.engine.changes:
            return self._rejected[1]
        root = self.root()
        found = {}
        if root is not None:
            for source, target in self.engine.pairs(REJECTED, self.engine.descendants(root)):
                found.setdefault(source, set()).add(target)
        self._rejected = (self.engine.changes, found)
        return found

    def proposals(self, library: Library) -> dict[str, Proposal]:
        """What ``Locatable`` proposes, by photo not located: kept until the
        universe, the files or their dates change."""
        state = (self.engine.changes, len(library), library.dates_read, id(library))
        if self._proposed[0] != state:
            self._proposed = (state, LOCATABLE.proposals(library))
        return self._proposed[1]


def outing_title(outing) -> str:
    """« Dimanche 14 juillet 2024, 9 h 05 – 17 h 30 · NIKON Z 5 »."""
    start, end = outing.start, outing.end
    same = (start.hour, start.minute) == (end.hour, end.minute)  # Within a minute: one time.
    hours = f"{start.hour} h {start:%M}" if same else f"{start.hour} h {start:%M} – {end.hour} h {end:%M}"
    if start.date() != end.date():
        hours = f"jusqu'au {end.day}, {end.hour} h {end:%M}"
    said = f"{day_title(start.date())}, {hours}"
    return f"{said} · {outing.camera}" if outing.camera else said


@dataclass(frozen=True)
class PlacesSource(BaseSource):
    """Photos, as the tab « Étiquettes » shows them for places: ``place``
    None, those not located yet (« À localiser »); a place, its photos and
    those of every place in it, then those proposed there (« Peut-être »).
    By outing, the latest first."""

    place: str | None = None
    label: str = "À localiser"
    container = "Subject"
    keeps_order = True
    # What ``elements`` worked out, for ``groups`` (the grid asks one, then the other).
    memo: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def key(self) -> str:
        return f"place:{self.place}" if self.place else "places:unlocated"

    @property
    def subject(self) -> str | None:
        """The subject its line stands for (its « … » menu: core/tags.TagKind.row_verbs)."""
        return self.place

    def tag(self, library: Library) -> str | None:
        return f"Lieu : {self.label}" if self.place else "À localiser"

    def empty_text(self, library: Library) -> str:
        if self.place:
            return "Aucune photo ici."
        return "Toutes les photos sont localisées."

    def as_rule(self, library: Library, query) -> None:
        return None

    def unlocated(self, library: Library) -> list:
        located = library.places.located()
        return [e for e in library.elements() if e.kind in SHOT and e.id not in located]

    def elements(self, library: Library) -> list:
        places = library.places
        proposed = places.proposals(library)
        if self.place:
            here = places.below(self.place)
            said = library.elements_of(places.tagged_below(self.place))
            maybe = [p.element for p in proposed.values() if p.subject in here]
        else:
            said, maybe = self.unlocated(library), []
        return by_outings(self.memo, said, maybe, library, proposed if not self.place else {})

    def groups(self, members: list) -> list[Group]:
        return outing_groups(self.memo, members)


def by_outings(memo: dict, said: list, maybe: list, library: Library, proposed: dict) -> list:
    """Photos said, then those maybe, each by outing the latest first (those
    without a capture date after), cut as all the library's photos are;
    what ``outing_groups`` needs kept in ``memo``."""
    found, by_outing = [], {}
    whole, offsets = library.outings(), library.cameras.offsets()
    for photos in (said, maybe):
        cut = among(whole, photos, offsets)
        ordered = [e for o in reversed(cut) for e in o.elements]
        by_outing.update((e.path, o) for o in cut for e in o.elements)
        found += ordered + [e for e in photos if e.taken_at is None]
    memo.clear()
    memo.update(outings=by_outing, maybe={e.path for e in maybe},
                proposed=proposed)  # By element identity.
    return found


def outing_groups(memo: dict, members: list) -> list[Group]:
    """By outing (« Peut-être » for those proposed here, or what is proposed
    to an outing still to say); without a capture date last."""
    from .attributes import Group
    by_outing, maybe = memo.get("outings", {}), memo.get("maybe", set())
    proposed = memo.get("proposed", {})
    def say(value):  # Its title, made when shown (a view of 50 000 photos has thousands of outings).
        outing, is_maybe, run = value
        title = outing_title(outing) if outing is not None else "Sans date de prise de vue"
        if is_maybe:
            return None, f"Peut-être · {title}"
        said = Counter(proposed[e.id].name for e in run if e.id in proposed) if proposed else None
        return None, f"Peut-être : {said.most_common(1)[0][0]} · {title}" if said else title
    found = []
    for (outing, is_maybe), run in groupby(members, key=lambda e: (by_outing.get(e.path), e.path in maybe)):
        run = list(run)
        found.append(Group((outing, is_maybe, run), run, say))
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
                     tooltip=f"Les photos prises à {place.name}", children=tuple(children), menu=True)
    roots = sorted((entry(p) for p in places.children(None) if counted.get(p.id)),
                   key=lambda e: (-e.count, e.sort))
    unlocated = PlacesSource(None, "À localiser")
    top = [Entry("places:unlocated", "À localiser", unlocated, len(unlocated.unlocated(library)), icon="place",
                 tooltip="Les photos dont on n'a pas encore dit où elles ont été prises, par sortie")]
    return [(Section("places-top", ""), top),
            (Section("places", "Lieux", "Cochez des photos, puis « Localiser… » : le lieu vient ici."), roots)]
