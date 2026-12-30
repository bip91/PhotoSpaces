"""Traits as the interface sees them (docs/05, migration step 7).

A trait is what an object can do: the interface offers a verb, a search
filter or an edit operation only where some object in play carries the
trait that declares it. Each ``ActionSpec`` (presentation/actions.py), searchable attribute
(core/attributes.py, core/suggest.py) and edit operation (core/edits.py) names its trait; a new
trait in the schema, with its declarations, is all it takes for its verbs and
filters to appear, and only on the objects that have it.

The objects in play: the elements chosen (or shown) with their files, the
space and the containers it holds. ``APPLICATION`` is the program's own: its
verbs (undo, text size) are always offered.

The engine knows the traits of a type (``Schema.type_traits``) and of one
object with their provenance (``Engine.traits_of``); no Qt here.
"""

from __future__ import annotations

from operator import attrgetter

from collections.abc import Iterable
from typing import TYPE_CHECKING

from photospaces.engine import Provenance
from photospaces.engine.media import TYPE_FOR_KIND

from .elements import Element, Kind

if TYPE_CHECKING:
    from .library import Library
    from .views import Source

APPLICATION = "Application"

# An element in the trash: it can be put back, or seen; its other traits
# (rate it, check it, put it in an album…) wait until it is back.
IN_TRASH = frozenset({"Restorable", "Previewable"})

# What a trait is called in the interface (the Infos panel lists them).
LABELS = {
    "Named": "Nom",
    "Datable": "Date de prise de vue",
    "Rateable": "Note (étoiles)",
    "Locatable": "Lieu",
    "Depictive": "Personnes",
    "Picturing": "Objets",
    "Editable": "Retouches",
    "Previewable": "Voir en grand",
    "Trashable": "Corbeille",
    "Restorable": "Dans la corbeille",
    "Checkable": "Coche",
    "Member": "Albums",
    "Stored": "Fichier sur le disque",
    "Face": "Visage",
}

# Where a trait comes from, in words: « type Photo » → « c'est une photo ».
_TYPE_WORDS = {"Element": "un élément", "Media": "une photo ou une vidéo", "Photo": "une photo",
               "Video": "une vidéo", "Document": "un fichier"}


def label(trait: str) -> str:
    return LABELS.get(trait, trait)


def kind_traits(library: Library, kind: Kind) -> frozenset[str]:
    """The traits of an element of this kind: its type's, and its file's."""
    schema = library.engine.schema
    return frozenset(schema.type_traits(TYPE_FOR_KIND[kind.value])) | frozenset(schema.type_traits("File"))


def carriers(library: Library, trait: str) -> frozenset[Kind]:
    """The kinds of element that carry the trait by their type."""
    return frozenset(k for k in Kind if trait in kind_traits(library, k))


def in_play(library: Library, elements: Iterable[Element] = (),
            shown: Source | None = None) -> frozenset[str]:
    """The traits of the objects in play: these elements (and their files),
    the container ``shown`` (the trash: empty it, put all back), the space,
    and the application's."""
    schema, engine = library.engine.schema, library.engine
    found = {APPLICATION, *schema.type_traits(engine.get(engine.space).type)}
    if shown is not None:
        found.update(schema.type_traits(shown.shows(library)))
    elements = list(elements)
    if elements and not elements[0].is_element:  # Faces, cameras: their own traits.
        for member in elements:
            found |= member.traits
        return frozenset(found)
    if elements and library.is_trashed(elements[0]):  # A view shows the trash or not, never both.
        found |= IN_TRASH
        kinds = {e.kind for e in elements if not library.is_trashed(e)}
    else:  # One pass, in C: a view of 50 000 photos (perf review, 2026-12-19).
        kinds = set(map(attrgetter("kind"), elements))
    for kind in kinds:
        found |= kind_traits(library, kind)
    return frozenset(found)


def element_traits(library: Library, elements: Iterable[Element]) -> frozenset[str]:
    """The traits of the elements alone (search filters apply to them)."""
    found: set[str] = {APPLICATION}
    elements = elements if isinstance(elements, list) else list(elements)
    for kind in {e.kind for e in elements}:
        found |= kind_traits(library, kind)
    return frozenset(found | grafted(library, elements))


def grafted(library: Library, elements: list[Element]) -> set[str]:
    """The traits some of the elements have by a link to a node of the
    tree that carries a role (a photo of a person: Depicts)."""
    engine, found, ids = library.engine, set(), None
    for nature in {r.nature for r in engine.schema.roles.values() if r.graft_trait}:
        by_target: dict[str, set[str]] = {}
        for link in engine.links(nature):
            by_target.setdefault(link.target, set()).add(link.source)
        for target, sources in by_target.items():
            if target not in engine.subjects:
                continue
            if ids is None:
                ids = {e.id for e in elements}
            if sources.isdisjoint(ids):
                continue
            for name, _ in engine.roles(target):
                role = engine.schema.roles[name]
                if role.graft_trait and role.nature == nature:
                    found.add(role.graft_trait)
    return found


def provenance(library: Library, element: Element) -> list[tuple[str, str]]:
    """Each trait of the element and where it comes from, in words:
    nothing acts at a distance unseen (docs/05, « Visibilité »)."""
    engine = library.engine
    found: list[Provenance] = []
    if element.id is not None and engine.get(element.id) is not None:
        found = engine.traits_of(element.id)
    else:  # Not yet registered: its type says the same.
        for t in reversed(engine.schema.chain(TYPE_FOR_KIND[element.kind.value])):
            found += [Provenance(n, f"type {t.name}") for n in t.traits]
    found += [Provenance(n, "fichier") for n in engine.schema.type_traits("File")]
    return [(p.trait, _via(p.via)) for p in found]


def _via(via: str) -> str:
    if via == "fichier":
        return "son fichier"
    if via.startswith("type "):
        name = via[5:]
        return f"c'est {_TYPE_WORDS.get(name, name)}"
    return via


__all__ = ["APPLICATION", "IN_TRASH", "LABELS", "carriers", "element_traits", "in_play", "kind_traits", "label", "provenance"]
