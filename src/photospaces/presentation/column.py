"""The left column: the space's containers (core/containers), as lines.

How a type of container is listed (its section, its lines, their counts, their
verbs) is a class derived from ``Listed``; ``COLUMN`` composes them. What the
tab « Étiquettes » lists is presentation/kinds.

No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from photospaces.core.containers import folder_tree, held
from photospaces.core.replicas import SparesSource
from photospaces.core.views import (
    AllSource, CheckedSource, CollectionSource, FolderSource, RecentSource, Source,
    TrashSource,
)
from photospaces.engine import Obj

if TYPE_CHECKING:
    from photospaces.core.library import Library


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
    emphasis: bool = False
    children: tuple[Entry, ...] = ()
    expanded: bool = False
    menu: bool = False  # Its line has a « … » menu (and a right click): what one does to it (an album, a folder).
    note: str = ""  # A word after its name, in grey: « débranché ».


class Listed:
    """How the containers of one type are listed."""

    type = ""  # The engine's.
    section = "top"
    order = 0  # Within its section; lines of equal order go by their ``sort``.

    def entries(self, library: Library, obj: Obj) -> list[Entry]:
        raise NotImplementedError


class EverythingListed(Listed):
    type = "Everything"

    def entries(self, library: Library, obj: Obj) -> list[Entry]:
        return [Entry("all", obj.attributes["name"], AllSource(),
                      len(library) - sum(len(files) - 1 for files in library.shared().values()))]


class SelectionListed(Listed):
    type, order = "Selection", 1

    def entries(self, library: Library, obj: Obj) -> list[Entry]:
        return [Entry("checked", obj.attributes["name"], CheckedSource(), len(library.checked()), emphasis=True)]


class RecentListed(Listed):
    """« Derniers ajouts »; then « Copies en trop », only when there are some."""

    type, order = "Recent", 2

    def entries(self, library: Library, obj: Obj) -> list[Entry]:
        source = RecentSource(obj.attributes.get("days", 30))
        found = [Entry("recent", obj.attributes["name"], source, len(source.elements(library)))]
        spares = len(library.replicas.spares())
        if spares:
            found.append(Entry(SparesSource.key, "Copies en trop", SparesSource(), spares,
                               tooltip="Les fichiers qui sont deux fois sur le même disque : on peut en jeter une "
                                       "copie, la photo reste. Les copies sur un autre disque (vos sauvegardes) "
                                       "n'y sont pas."))
        return found


class VolumeListed(Listed):
    """The folders opened on a volume (a disk), each with its subfolders; a
    volume with no folder opened on this device is not listed."""

    type, section = "Volume", "folders"

    def entries(self, library: Library, obj: Obj) -> list[Entry]:
        roots = [r for r in library.roots if library.volume_of(r) == obj.id]
        if not roots:
            return []
        counts, children = folder_tree(library)
        return [replace(self._line(library, root, counts, children, True), sort=f"{library.roots.index(root):06}")
                for root in roots]

    def _line(self, library: Library, folder: Path, counts: dict, children: dict, top: bool = False) -> Entry:
        away = top and folder in library.unplugged
        subfolders = sorted(children.get(folder, ()), key=lambda f: f.name.lower())
        access = library.accesses[library.root_of(folder)]
        tooltip = access.address if top or not access.read_only else ""
        if away and access.read_only:
            tooltip += f"\n{access.said_wrong or access.why_away(folder)}\nSes photos restent visibles et cherchables."
        elif away:
            tooltip += ("\nDébranché : ses photos restent visibles et cherchables ; "
                        "branchez son disque pour les ouvrir, les retoucher ou les jeter.")
        return Entry(f"folder:{folder}", folder.name or str(folder), FolderSource(folder),
                     counts.get(folder, 0), tooltip=tooltip,
                     children=tuple(self._line(library, f, counts, children) for f in subfolders),
                     expanded=top, note=access.note if away else "", menu=top)


class AlbumListed(Listed):
    type, section = "Album", "collections"
    icon, tooltip = "album", "Album"

    def count(self, library: Library, collection) -> int | None:
        return len(library.elements_of(collection.members))

    def entries(self, library: Library, obj: Obj) -> list[Entry]:
        collection = library.collections.get(obj.id)
        if collection is None:
            return []
        source = CollectionSource(collection.id, collection.name)
        return [Entry(source.key, collection.name, source, self.count(library, collection),
                      sort=collection.name.casefold(), icon=self.icon, tooltip=self.tooltip,
                      menu=True)]


class RuleListed(AlbumListed):
    type = "SavedSearch"
    icon, tooltip = "rule", "Règle : se remplit toute seule. Choisissez-la pour voir ses photos."

    def count(self, library: Library, collection) -> int | None:
        """None: its count is a whole search, and the column is rebuilt after every
        change (10 rules over 50 000 photos: 0,2 s). Its photos are looked for when it
        is chosen (decided 2026-12-19)."""
        return None


class TrashListed(Listed):
    type, section = "Trash", "end"

    def entries(self, library: Library, obj: Obj) -> list[Entry]:
        return [Entry("trash", obj.attributes["name"], TrashSource(), library.trash_count(), icon="trash")]


COLUMN: tuple[Listed, ...] = (EverythingListed(), SelectionListed(), RecentListed(), VolumeListed(),
                              AlbumListed(), RuleListed(), TrashListed())


def column(library: Library, listed: Iterable[Listed] = COLUMN) -> list[tuple[Section, list[Entry]]]:
    """The left column: each section with its lines, in order."""
    by_type = {l.type: l for l in listed}
    lines: dict[str, list[tuple[int, str, Entry]]] = {s.key: [] for s in SECTIONS}
    for obj in held(library):
        how = by_type.get(obj.type)
        if how is not None:
            lines[how.section] += [(how.order, entry.sort, entry) for entry in how.entries(library, obj)]
    return [(s, [e for _, _, e in sorted(lines[s.key], key=lambda l: l[:2])]) for s in SECTIONS]
