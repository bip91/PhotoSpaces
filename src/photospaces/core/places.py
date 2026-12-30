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

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from itertools import groupby
from typing import TYPE_CHECKING

from .attributes import day_title
from .collections import Change
from .outings import among
from .people import REJECTED
from .proposals import Proposal
from .elements import SHOT
from .tags import TAGGED, Subject, TagKind
from .topics import WHERE
from .views import BaseSource

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library

LEVELS = ("country", "region", "county", "town")  # The base's levels; none: the person's own place.
BY = "outings:1"  # What proposes a place: the outing a photo is in (and the version of its cutting).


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

    def _place(self, name: str, parent: str | None, level: str = "", **more) -> str:
        """The place ``name`` in ``parent``: the one there, or a new one (in the operation)."""
        folded = name.strip().casefold()
        found = next((p for p in self.children(parent) if p.name.casefold() == folded), None)
        if found is not None:
            return found.id
        attributes = {"name": name.strip(), "level": level or None, **more}
        if parent is None:
            return self.new_subject(name.strip(), {k: v for k, v in attributes.items() if k != "name"})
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

    def locate_found(self, elements: Iterable[str], found, by: str | None = None,
                     place_id: str | None = None) -> Change:
        """A place found online (core/online.Candidate) put in its place in
        the base, the missing levels made (« France › Bretagne › Ille-et-
        Vilaine › Cancale »), its coordinates and references kept, the photos
        linked to it. A place of the same name the person made by hand (no
        level, no reference) is taken up: moved there with its photos, not
        made twice. ``place_id``: that place is the one found (« Chercher en
        ligne pour le ranger »: no photo needed). One operation."""
        elements = list(dict.fromkeys(elements))
        known = next((p for name, value in found.refs.items() if (p := self.by_ref(name, value))), None)
        folded = found.name.strip().casefold()
        by_hand = self.get(place_id) if place_id is not None else None
        if by_hand is None and known is None:
            by_hand = next((p for p in self if p.name.casefold() == folded and not p.level
                            and not self.engine.subjects[p.id].attributes.get("refs")), None)
        if by_hand is not None and known is not None and known.id != by_hand.id:
            # Found online already: its photos join the place known; the one made by hand goes if empty.
            elements = list(dict.fromkeys(elements + self.tagged(by_hand.id)))
            merged, by_hand = by_hand, None
        else:
            merged = None
            if by_hand is not None:
                known = None
        located = self.located()
        with self.engine.operation(f"Localiser : {found.name}", self.author) as op:
            if known is not None:
                place_id = known.id
            else:
                parent = None
                for i, (name, level) in enumerate(found.chain):
                    last = i == len(found.chain) - 1
                    more = {"latitude": found.latitude, "longitude": found.longitude,
                            "refs": dict(found.refs) or None} if last else {}
                    more = {k: v for k, v in more.items() if v is not None}
                    if last and by_hand is not None:  # Taken up: moved under its chain, told where it is.
                        if by_hand.parent != parent:
                            self.engine.move(by_hand.id, parent or self.made_root())
                        self.engine.update(by_hand.id, {"level": level or None, **more}, expected_rev=None)
                        parent = by_hand.id
                    else:
                        parent = self._place(name, parent, level, **more)
                place_id = parent
            for element in elements:
                if located.get(element) == place_id:
                    continue
                if element in located:
                    for link in self.engine.links(TAGGED, source=element, target=located[element]):
                        self.engine.unlink(link.id)
                self.engine.link(TAGGED, element, place_id, {"by": by} if by else None)
            if merged is not None and not self.children(merged.id) and not self.tagged(merged.id) \
                    and not self.engine.links(REJECTED, target=merged.id):
                self.engine.delete(merged.id)
        return Change(place_id, op)

    def locate_each(self, places: dict[str, list[str]], by: str | None = BY) -> Change:
        """« C'est bien ici »: each photo at the place proposed to it (place →
        its photos), what proposed it kept on the link. One operation."""
        located = self.located()
        wanted = {p: [e for e in es if located.get(e) != p] for p, es in places.items()}
        wanted = {p: es for p, es in wanted.items() if es}
        if not wanted:
            return Change("", None)
        names = ", ".join(self.get(p).name for p in wanted if self.get(p))
        with self.engine.operation(f"Localiser : {names}", self.author) as op:
            for place_id, elements in wanted.items():
                for element in elements:
                    if element in located:
                        for link in self.engine.links(TAGGED, source=element, target=located[element]):
                            self.engine.unlink(link.id)
                    self.engine.link(TAGGED, element, place_id, {"by": by} if by else None)
        return Change(next(iter(wanted)), op)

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
        """By element not located: the place most of its outing's located
        photos are at, unless said not to be there; its score, their share.
        Kept until the universe, the files or their dates change."""
        state = (self.engine.changes, len(library), library.dates_read, id(library))
        if self._proposed[0] == state:
            return self._proposed[1]
        located, rejected, found = self.located(), self.rejected(), {}
        if located:
            titles: dict[str, str] = {}

            def title(place: str) -> str:
                return titles.get(place) or titles.setdefault(place, self.title(place))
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
                            found[e.id] = Proposal(e, place, title(place), round(n / total, 3), BY)
                        continue
                    if first is None:
                        place, n = ranked[0]
                        first = (place, title(place), round(n / total, 3))
                    found[e.id] = Proposal(e, first[0], first[1], first[2], BY)
        self._proposed = (state, found)
        return found

    def not_here(self, elements: Iterable[str], place_id: str | None = None,
                 proposed: dict | None = None) -> Change:
        """« Pas ici »: a photo located is no longer said to be there; a photo
        only proposed (at ``place_id``, else its proposal's) is said not to
        be, and is not proposed there again. One operation."""
        located, wanted = self.located(), list(dict.fromkeys(elements))
        unlink = [link.id for e in wanted if e in located
                  for link in self.engine.links(TAGGED, source=e, target=located[e])]
        proposed = self._proposed[1] if proposed is None else proposed
        refuse = [(e, place_id or proposed[e].subject) for e in wanted
                  if e not in located and (place_id or e in proposed)]
        if not unlink and not refuse:
            return Change("", None)
        with self.engine.operation("Pas ici", self.author) as op:
            for link in unlink:
                self.engine.unlink(link)
            for element, place in refuse:
                self.engine.link(REJECTED, element, place)
        return Change("", op)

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
