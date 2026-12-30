"""The kinds of the tab « Étiquettes », as shown: what each lets one say
(its topic), what it shows first, its column, the verbs of its lines. One
class a kind, on what the core holds of it (core/tags.TagKind); ``the_kinds``
composes them. No Qt.
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from photospaces.core.events import EventsSource
from photospaces.core.folding import fold
from photospaces.core.naming import FacesSource
from photospaces.core.places import PlacesSource
from photospaces.core.records import CamerasSource, cameras
from photospaces.core.things import ThingsSource, categories_shown

from .column import Entry, Section
from .topics import OCCASION, WHAT, WHERE, WHO, WHOSE, Topic

if TYPE_CHECKING:
    from photospaces.core.library import Library

Column = list[tuple[Section, list[Entry]]]
RowVerb = tuple[str, str, bool]  # Its key, its words, possible now.
RENAME: RowVerb = ("rename", "Renommer…", True)


class KindShown:
    """A kind the application knows nothing particular of: classification only."""

    key = ""
    label = ""
    topic: Topic | None = None  # What one says with it, in the menus (« Où » for the places).
    opens_by_click = False  # Its column a tree that a click opens (docs/05, A16).
    ready_alone = False  # Offered without a recogniser proposing to it (the person says).

    def __init__(self, library: Library) -> None:
        self.library = library

    @property
    def tags(self):
        """What the core holds of it (core/tags.TagKind), if it is a kind of tag."""
        return self.library.tags.get(self.key)

    @property
    def ready(self) -> bool:
        return self.ready_alone or (self.tags is not None and self.tags.recogniser is not None)

    def first_source(self):
        """What the tab shows first (None: nothing yet)."""
        return None

    def column(self) -> Column:
        return []

    def row_verbs(self, subject_id: str) -> list[RowVerb]:
        """The verbs of a subject's line (its « … » menu)."""
        return [RENAME]


class PeopleShown(KindShown):
    key, label, topic = "people", "Personnes", WHO

    def first_source(self):
        return FacesSource("unnamed")

    def row_verbs(self, subject_id: str) -> list[RowVerb]:
        """Her birth is an event (core/events), its date said here."""
        return [("born", "Date de naissance…", True), RENAME, ("delete", "Supprimer…", True)]

    def column(self) -> Column:
        """The faces to name, those left unidentified, then each person named,
        with the number of her faces."""
        library = self.library
        faces = getattr(library, "faces", None)
        counted = faces.counts(library) if faces is not None else Counter()
        top = [Entry("faces:unnamed", "À nommer", FacesSource("unnamed", label="À nommer"),
                     counted["unnamed"], icon="faces",
                     tooltip="Les visages trouvés sur les photos, que personne n'a encore nommés"),
               Entry("faces:unidentified", "Non identifiés", FacesSource("unidentified", label="Non identifiés"),
                     counted["unidentified"], icon="faces",
                     tooltip="Les visages laissés de côté : on peut encore les nommer")]
        people = sorted((Entry(f"faces:{p.id}", p.name, FacesSource(person_id=p.id, label=p.name),
                               counted[p.id], sort=p.name.casefold(), icon="person", verbs=("rename",),
                               tooltip=self._born(p) + _recognised(counted[f"recognised:{p.id}"]), menu=True)
                         for p in library.people), key=lambda e: e.sort)
        return [(Section("faces", "Visages"), top),
                (Section("people", "Personnes", "Cochez des visages, puis « Nommer » : la personne vient ici."),
                 people)]

    def _born(self, person) -> str:
        """« Lucie, naissance le 14/06/1975 » (her birth event, core/events), or her name."""
        born = self.library.events.born(person.id)
        return f"{person.name}, naissance le {born.day:02d}/{born.month:02d}/{born.year}" if born else person.name


def _recognised(count: int) -> str:
    return f" · dont {count} reconnu{'s' if count > 1 else ''} automatiquement" if count else ""


class TreeShown(KindShown):
    """A kind whose subjects are a tree: what waits to be said, then the tree,
    each branch with its photos, the fullest first; one with no photo left out."""

    opens_by_click = True

    def branches(self, nodes, counted: dict) -> list[Entry]:
        found = [(n, len(counted.get(self.identity(n), ()))) for n in nodes]
        return sorted((self.line(n, count, tuple(self.branches(self.children(n), counted)))
                       for n, count in found if count), key=lambda e: (-e.count, e.sort))

    def identity(self, node) -> str:
        return node.id

    def children(self, node) -> list:
        return self.tags.children(node.id)

    def line(self, node, count: int, children: tuple[Entry, ...]) -> Entry:
        raise NotImplementedError


class ThingsShown(TreeShown):
    """The tree is the vocabulary's (core/categories): a category under two
    parents is under each."""

    key, label, topic = "things", "Objets", WHAT

    def first_source(self):
        return ThingsSource()

    def children(self, node) -> list:
        return self.tags.categories.children(node.key)

    def identity(self, node) -> str:
        return node.key

    def line(self, node, count: int, children: tuple[Entry, ...]) -> Entry:
        return Entry(f"thing:{node.key}", node.name, ThingsSource(node.key, node.name), count,
                     sort=fold(node.name), icon="album",
                     tooltip=f"Les photos « {node.name} », confirmées puis proposées", children=children)

    def column(self) -> Column:
        library, categories = self.library, self.tags.categories
        counted: dict[str, set[str]] = {}
        for element, keys in categories_shown(library).items():
            for key in keys:
                if key in categories:
                    for k in {key} | categories.ancestors(key):
                        counted.setdefault(k, set()).add(element)
        top = [Entry("things:proposed", "À confirmer", ThingsSource(), len(self.tags.sighted(library)), icon="faces",
                     tooltip="Les photos où l'analyse croit voir un objet ou un lieu : à confirmer ou non")]
        return [(Section("proposed", "Proposés"), top),
                (Section("things", "Catégories", "Rien de reconnu pour le moment."),
                 self.branches(categories.roots(), counted))]


class PlacesShown(TreeShown):
    key, label, topic = "places", "Lieux", WHERE
    ready_alone = True

    def first_source(self):
        return PlacesSource(None, "À localiser")

    def row_verbs(self, subject_id: str) -> list[RowVerb]:
        place = self.tags.get(subject_id)
        if place is None:
            return []
        return [("wikipedia", "Voir sur Wikipédia", True),
                ("map", "Voir sur la carte", self.tags.on_a_map(subject_id)),
                ("rank", "Chercher en ligne pour le ranger…" if not place.level else "Chercher de nouveau en ligne…",
                 True),
                RENAME]

    def line(self, node, count: int, children: tuple[Entry, ...]) -> Entry:
        return Entry(f"place:{node.id}", node.name, PlacesSource(node.id, node.name), count,
                     sort=node.name.casefold(), icon="place", tooltip=f"Les photos prises à {node.name}",
                     children=children, menu=True)

    def column(self) -> Column:
        places, counted = self.tags, {}
        for element, place in places.located().items():
            for p in places.chain(place):
                counted.setdefault(p.id, set()).add(element)
        first = self.first_source()
        top = [Entry("places:unlocated", "À localiser", first, len(first.unlocated(self.library)), icon="place",
                     tooltip="Les photos dont on n'a pas encore dit où elles ont été prises, par sortie")]
        return [(Section("places-top", ""), top),
                (Section("places", "Lieux", "Cochez des photos, puis « Localiser… » : le lieu vient ici."),
                 self.branches(places.children(None), counted))]


class EventsShown(TreeShown):
    key, label, topic = "events", "Événements", OCCASION
    ready_alone = True

    def first_source(self):
        return EventsSource(None, "À classer")

    def row_verbs(self, subject_id: str) -> list[RowVerb]:
        event = self.tags.get(subject_id)
        if event is None or event.category:
            return [RENAME]
        return [("dates", "Dates…", True), ("person", "Ajouter une personne…", True), RENAME]

    def line(self, node, count: int, children: tuple[Entry, ...]) -> Entry:
        return Entry(f"event:{node.id}", node.name, EventsSource(node.id, node.name), count,
                     sort=node.name.casefold(), icon="calendar", tooltip=f"Les photos de « {node.name} »",
                     children=children, menu=True)

    def column(self) -> Column:
        events, counted = self.tags, {}
        for element, nodes in events.said().items():
            for node in nodes:
                event = events.get(node)
                while event is not None:
                    counted.setdefault(event.id, set()).add(element)
                    event = events.get(event.parent) if event.parent else None
        first = self.first_source()
        top = [Entry("events:unsaid", "À classer", first, len(first.unsaid(self.library)), icon="calendar",
                     tooltip="Les photos qui ne sont encore dans aucun événement, par sortie")]
        return [(Section("events-top", ""), top),
                (Section("events", "Événements",
                         "Cochez les photos d'un moment, puis « Événement… » : il vient ici."),
                 self.branches(events.children(None), counted))]


class DataShown(KindShown):
    """« Autres données » (core/records): not tags, the small objects one
    otherwise reaches only through others."""

    key, label, topic = "data", "Autres données", WHOSE
    ready_alone = True

    def first_source(self):
        return CamerasSource()

    def column(self) -> Column:
        entry = Entry("data:cameras", "Appareils", CamerasSource(), len(cameras(self.library)), icon="camera",
                      tooltip="Les appareils qui ont pris les photos : à qui, leur horloge")
        return [(Section("data", "Données"), [entry])]


class AllShown(KindShown):
    """All the tags, whatever their kind: to come."""

    key, label = "all", "Toutes les étiquettes"


def the_kinds(library: Library) -> list[KindShown]:
    """Those of the tab, in order."""
    return [kind(library) for kind in (PeopleShown, ThingsShown, PlacesShown, EventsShown, AllShown, DataShown)]
