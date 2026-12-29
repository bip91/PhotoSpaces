"""The containers of the space: what the left column lists (docs/05,
migration step 6).

Every container is an object held by the space: « Toutes les photos »,
« Photos cochées », « Derniers ajouts », the opened folders (their volumes),
the albums and rules, the trash. What a type of container is to the
interface (where it goes, what it is called, its members, its count, its
verbs) is declared once, in a ``ContainerKind`` of the ``CONTAINERS``
registry: a new type of container appears in the column by itself, like a
new facet in the suggestions or a new action in « Que faire ? ».
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from operator import attrgetter
from pathlib import Path
from typing import TYPE_CHECKING

from photospaces.engine import Obj
from photospaces.engine.engine import HOLDS, SYSTEM

from .folding import fold
from .views import (
    AllSource, CheckedSource, CollectionSource, FolderSource, RecentSource, Source,
    TrashSource,
)

if TYPE_CHECKING:
    from .library import Library


@dataclass(frozen=True)
class Section:
    key: str
    label: str  # Empty: its entries are at the top level, without a header.
    empty_hint: str = ""
    hint_tooltip: str = ""
    add: str = ""  # A verb shown « + » on its title (an action's id): « Ajouter un dossier… ».
    add_tip: str = ""


SECTIONS = (
    Section("top", ""),
    Section("folders", "Dossiers", "Aucun dossier pour l'instant : « + » pour en ajouter un",
            add="open_folder", add_tip="Ajouter un dossier de photos : sur ce disque, une clé, une carte, "
                                       "un disque externe, un partage…"),
    Section("collections", "Collections", "Cochez des photos, puis « Album »",
            "Ou bien enregistrez une recherche : c'est une règle."),
    Section("end", ""),
)


@dataclass(frozen=True)
class Entry:
    """One line of the left column."""

    key: str
    label: str
    source: Source
    count: int | None  # None: not counted (a rule: its photos are looked for when chosen).
    sort: str = ""
    icon: str | None = None  # A name the interface knows how to draw.
    tooltip: str = ""
    verbs: tuple[str, ...] = ()  # « rename », « delete », « close »: shown under the list.
    emphasis: bool = False
    children: tuple[Entry, ...] = ()
    expanded: bool = False
    menu: bool = False  # Its line has a « … » menu (and a right click): its own verbs (a place's).
    note: str = ""  # A word after its name, in grey: « débranché ».


@dataclass(frozen=True)
class ContainerKind:
    type: str  # The engine's type.
    section: str
    order: int  # Within its section; entries of equal order sort by their ``sort``.
    entries: Callable[[Library, Obj], list[Entry]]
    standard: dict | None = None  # Attributes, if every space has one from the start.


CONTAINERS: dict[str, ContainerKind] = {}


def register(kind: ContainerKind) -> None:
    CONTAINERS[kind.type] = kind


def unregister(type_name: str) -> None:
    CONTAINERS.pop(type_name, None)


def ensure_standard(library: Library) -> None:
    """The standard containers the space lacks are created, held by the
    space, by one system operation."""
    engine = library.engine
    held = {engine.get(link.target).type for link in engine.links(HOLDS, source=engine.space)}
    missing = [k for k in CONTAINERS.values() if k.standard is not None and k.type not in held]
    if not missing:
        return
    with engine.operation("Contenants de la Photothèque", SYSTEM, "system"):
        for kind in missing:
            container = engine.create(kind.type, dict(kind.standard))
            engine.link(HOLDS, engine.space, container)


def held(library: Library) -> list[Obj]:
    """The space's containers, of the types the registry knows."""
    engine = library.engine
    objects = (engine.get(link.target) for link in engine.links(HOLDS, source=engine.space))
    return [obj for obj in objects if obj is not None and obj.type in CONTAINERS]


def column(library: Library) -> list[tuple[Section, list[Entry]]]:
    """The left column: each section with its entries, in order."""
    by_section: dict[str, list[tuple[int, Entry]]] = {s.key: [] for s in SECTIONS}
    for obj in held(library):
        kind = CONTAINERS[obj.type]
        by_section[kind.section].extend((kind.order, entry) for entry in kind.entries(library, obj))
    return [(section, [e for _, e in sorted(by_section[section.key], key=lambda p: (p[0], p[1].sort))])
            for section in SECTIONS]


# -- the standard kinds ---------------------------------------------------------------


def _name(obj: Obj, default: str) -> str:
    return obj.attributes.get("name", default)


def _everything(library: Library, obj: Obj) -> list[Entry]:
    return [Entry("all", _name(obj, "Toutes les photos"), AllSource(),
                  len(library) - sum(len(files) - 1 for files in library.shared().values()))]


def _selection(library: Library, obj: Obj) -> list[Entry]:
    return [Entry("checked", _name(obj, "Photos cochées"), CheckedSource(), len(library.checked()),
                  emphasis=True)]


def _recent(library: Library, obj: Obj) -> list[Entry]:
    source = RecentSource(obj.attributes.get("days", 30))
    found = [Entry("recent", _name(obj, "Derniers ajouts"), source, len(source.elements(library)))]
    spares = len(library.replicas.spares())
    if spares:  # Only when there are some.
        from .replicas import SparesSource
        found.append(Entry(SparesSource.key, "Copies en trop", SparesSource(), spares,
                           tooltip="Les fichiers qui sont deux fois sur le même disque : on peut en jeter une copie, "
                                   "la photo reste. Les copies sur un autre disque (vos sauvegardes) n'y sont pas."))
    return found


def _trash(library: Library, obj: Obj) -> list[Entry]:
    return [Entry("trash", _name(obj, "Corbeille"), TrashSource(), library.trash_count(), icon="trash")]


def _collection(library: Library, obj: Obj) -> list[Entry]:
    collection = library.collections.get(obj.id)
    if collection is None:
        return []
    source = CollectionSource(collection.id, collection.name)
    album = collection.is_album
    # A rule is not counted here: its count is a whole search, and the column
    # is rebuilt after every change (10 rules over 50 000 photos: 0,2 s). Its
    # photos are looked for when it is chosen (decided 2026-12-19).
    count = len(library.elements_of(collection.members)) if album else None
    return [Entry(source.key, collection.name, source, count,
                  sort=collection.name.casefold(), icon="album" if album else "rule",
                  tooltip="Album" if album else
                  "Règle : se remplit toute seule. Choisissez-la pour voir ses photos.",
                  verbs=("rename", "delete"))]


def folder_tree(library: Library) -> tuple[dict[Path, int], dict[Path, set[Path]]]:
    """Elements per folder (subfolders included) and subfolders of each folder,
    in one pass over the elements: the column is rebuilt often."""
    # By text first (Element.folder_text): one Path per distinct folder, not
    # per element (50 000 elements: 0,6 s → a few ms, tools/bench_search.py).
    by_text = Counter(map(attrgetter("folder_text"), library.elements()))
    direct = {Path(text): n for text, n in by_text.items()}
    counts: dict[Path, int] = {}
    children: dict[Path, set[Path]] = {}
    for root in library.roots:
        counts[root] = 0
    for folder, n in direct.items():
        root = library.root_of(folder)
        if root is None:
            continue
        current = folder
        while True:
            counts[current] = counts.get(current, 0) + n
            if current == root or current.parent == current:
                break
            children.setdefault(current.parent, set()).add(current)
            current = current.parent
    return counts, children


def _volume(library: Library, obj: Obj) -> list[Entry]:
    """The folders opened on a volume (a disk), each with its subfolders. A
    volume with no folder opened on this device is not listed."""
    roots = [r for r in library.roots if library.volume_of(r) == obj.id]
    if not roots:
        return []
    counts, children = folder_tree(library)
    return [line for root in roots for line in _opened(library, root, counts, children)]


def _opened(library: Library, root: Path, counts: dict, children: dict) -> list[Entry]:

    away = root in library.unplugged

    def entry(folder: Path, top: bool) -> Entry:
        subfolders = sorted(children.get(folder, ()), key=lambda f: f.name.lower())
        tooltip = str(folder)
        if away and top:
            tooltip += ("\nDébranché : ses photos restent visibles et cherchables ; "
                        "branchez son disque pour les ouvrir, les retoucher ou les jeter.")
        return Entry(f"folder:{folder}", folder.name or str(folder), FolderSource(folder),
                     counts.get(folder, 0), tooltip=tooltip, verbs=("close",) if top else (),
                     children=tuple(entry(f, False) for f in subfolders), expanded=top,
                     note="débranché" if away and top else "", menu=top)

    return [replace(entry(root, True), sort=f"{library.roots.index(root):06}")]


for _kind in (
    ContainerKind("Everything", "top", 0, _everything, {"name": "Toutes les photos"}),
    ContainerKind("Selection", "top", 1, _selection, {"name": "Photos cochées"}),
    ContainerKind("Recent", "top", 2, _recent, {"name": "Derniers ajouts", "days": 30}),
    ContainerKind("Volume", "folders", 0, _volume),
    ContainerKind("Album", "collections", 0, _collection),
    ContainerKind("SavedSearch", "collections", 0, _collection),
    ContainerKind("Trash", "end", 0, _trash, {"name": "Corbeille"}),
):
    register(_kind)

__all__ = ["CONTAINERS", "ContainerKind", "Entry", "SECTIONS", "Section", "column", "ensure_standard",
           "folder_tree", "held", "register", "unregister"]


# -- the column of the page « Étiquettes » (docs/05, A16; maquette Personnes) ----------------

TAG_SECTIONS = (
    Section("faces", "Visages"),
    Section("people", "Personnes", "Cochez des visages, puis « Nommer » : la personne vient ici."),
)


def tags_column(library: Library) -> list[tuple[Section, list[Entry]]]:
    """The column of the page « Étiquettes », type « Personnes »: the faces
    to name, those left unidentified, then each person named, with the
    number of her faces."""
    from collections import Counter

    from .naming import FacesSource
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
                           tooltip=_born(library, p) + _recognised(counted[f"recognised:{p.id}"]), menu=True)
                     for p in library.people), key=lambda e: e.sort)
    return [(TAG_SECTIONS[0], top), (TAG_SECTIONS[1], people)]


def _recognised(count: int) -> str:
    return f" · dont {count} reconnu{'s' if count > 1 else ''} automatiquement" if count else ""


def _born(library: Library, person) -> str:
    """« Lucie, née le 14/06/1975 » (her birth event, core/events), or her name."""
    events = getattr(library, "events", None)
    born = events.born(person.id) if events is not None else None
    return f"{person.name}, naissance le {born.day:02d}/{born.month:02d}/{born.year}" if born else person.name


def things_column(library: Library, recogniser) -> list[tuple[Section, list[Entry]]]:
    """The column of the page « Étiquettes », type « Objets »: the photos to
    confirm, then the tree of categories (docs/05, A16): each with the photos
    of its branch, proposed or confirmed, closed at first; a branch with no
    photo is left out; a category under two parents is under each."""
    from .things import ThingsSource, proposals, shown
    categories = library.things.categories
    counted: dict[str, set[str]] = {}
    for element, keys in shown(library, recogniser).items():
        for key in keys:
            if key in categories:
                for k in {key} | categories.ancestors(key):
                    counted.setdefault(k, set()).add(element.id)

    def entry(category) -> Entry:
        children = sorted((entry(c) for c in categories.children(category.key) if counted.get(c.key)),
                          key=lambda e: (-e.count, e.sort))
        return Entry(f"thing:{category.key}", category.name, ThingsSource(recogniser, category.key, category.name),
                     len(counted[category.key]), sort=fold(category.name), icon="album",
                     tooltip=f"Les photos « {category.name} », confirmées puis proposées",
                     children=tuple(children))
    roots = sorted((entry(c) for c in categories.roots() if counted.get(c.key)), key=lambda e: (-e.count, e.sort))
    top = [Entry("things:proposed", "À confirmer", ThingsSource(recogniser, None, "À confirmer"),
                 len(proposals(library, recogniser)), icon="faces",
                 tooltip="Les photos où l'analyse croit voir un objet ou un lieu : à confirmer ou non")]
    return [(Section("proposed", "Proposés"), top),
            (Section("things", "Catégories", "Rien de reconnu pour le moment."), roots)]
