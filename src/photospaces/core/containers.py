"""The containers of the space (docs/05, migration step 6): « Toutes les
photos », « Photos cochées », « Derniers ajouts », the opened folders (their
volumes), the albums and rules, the trash are objects held by the space. How
they are listed is presentation/column.

No Qt.
"""

from __future__ import annotations

from collections import Counter
from operator import attrgetter
from pathlib import Path
from typing import TYPE_CHECKING

from photospaces.engine import Obj
from photospaces.engine.engine import HOLDS, SYSTEM

if TYPE_CHECKING:
    from .library import Library


def ensure_standard(library: Library) -> None:
    """The standard containers the space lacks (``ObjectType.standard``) are
    created, held by the space, by one system operation."""
    engine = library.engine
    there = {engine.get(link.target).type for link in engine.links(HOLDS, source=engine.space)}
    missing = [t for t in engine.schema.types.values() if t.standard is not None and t.name not in there]
    if not missing:
        return
    with engine.operation("Contenants de la Photothèque", SYSTEM, "system"):
        for kind in missing:
            engine.link(HOLDS, engine.space, engine.create(kind.name, dict(kind.standard)))


def held(library: Library) -> list[Obj]:
    """The space's containers, the volumes among them."""
    engine = library.engine
    kinds = {*engine.schema.subtypes("Container"), "Volume"}
    objects = (engine.get(link.target) for link in engine.links(HOLDS, source=engine.space))
    return [obj for obj in objects if obj is not None and obj.type in kinds]


def folder_tree(library: Library) -> tuple[dict[Path, int], dict[Path, set[Path]]]:
    """Elements per folder (subfolders included) and subfolders of each folder,
    in one pass over the elements; kept until they change: the column is rebuilt often."""
    state = (library.generation, tuple(library.roots))
    if library.folders_known[0] != state:
        library.folders_known = (state, _folder_tree(library))
    return library.folders_known[1]


def _folder_tree(library: Library) -> tuple[dict[Path, int], dict[Path, set[Path]]]:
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
