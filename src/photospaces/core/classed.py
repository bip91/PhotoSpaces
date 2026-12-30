"""What one does to a category itself: the trait ``Thing``. The person makes her
own under those that came with the application (« Mésange bleue » under
« Passereaux »), puts one elsewhere, or in a second place too.

The objects are the categories' nodes; where one goes is said by a category's key
(core/things: its reference in the vocabulary, or, of the person's own, its
identity), empty for the top of the tree. The tree itself is core/things.

No Qt.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from photospaces.engine import ALSO_IN, Field
from photospaces.engine.model import verb

from .collections import Change
from .parameters import AName, ASubject, Refused
from .subjects import OfSubjects

if TYPE_CHECKING:
    from .library import Library

NOTHING = Change("", None)


class ThePlace(ASubject):
    """A category to go under, or the top of the tree (empty)."""

    def values(self, library: Library) -> tuple[tuple[str, str], ...]:
        return ("", "En haut de la liste"), *super().values(library)


class Thing(OfSubjects):
    def __init__(self) -> None:
        super().__init__("Thing", (
            # The first version's key (« boat »), read only to be turned into a reference once (core/tags).
            Field("recognised"),
            # The person put it there: it is under its node's parent, whatever the vocabulary says.
            Field("placed", "bool")))

    @verb("Nouvelle catégorie dessous", AName("name", "le nom de la catégorie"))
    def add(self, library: Library, objects: list[str], name: str) -> Change:
        """A category of the person's own, under this one."""
        things = library.things
        known = things.named(name)
        if known is not None:
            raise Refused(f"« {known.name} » existe déjà : {things.path(known.key)}.")
        if not objects:
            return NOTHING
        with library.engine.operation(f"Nouvelle catégorie « {name} »", library.author) as op:
            made = things.made_new(name, things.get(objects[0]).key)
        return Change(made, op)

    @verb("Déplacer vers", ThePlace("parent", "une catégorie", "things"))
    def move(self, library: Library, objects: list[str], parent: str) -> Change:
        """Under this one, and nowhere else any more; what is under it follows."""
        things, engine = library.things, library.engine
        above = (parent,) if parent else ()
        moved = [t for t in map(things.get, objects) if things.categories.get(t.key).parents != above]
        for t in moved:
            self._refuse_circle(things, t, parent)
        if not moved:
            return NOTHING
        with engine.operation(f"Déplacer « {', '.join(t.name for t in moved)} »", library.author) as op:
            there = things.made(parent) if parent else things.made_root()
            for t in moved:
                for link in engine.links(ALSO_IN, source=t.id):
                    engine.unlink(link.id)
                engine.move(t.id, there)
                engine.update(t.id, {"placed": True if t.key in things.shipped else None}, expected_rev=None)
        return Change(moved[0].id, op)

    @verb("Aussi dans", ASubject("parent", "une catégorie", "things"))
    def also_in(self, library: Library, objects: list[str], parent: str) -> Change:
        """Under this one too: the same category, the same photos, in both places."""
        things = library.things
        added = [t for t in map(things.get, objects) if parent not in things.categories.get(t.key).parents]
        for t in added:
            self._refuse_circle(things, t, parent)
        if not added:
            return NOTHING
        with library.engine.operation(f"« {', '.join(t.name for t in added)} » aussi dans "
                                      f"« {things.name_of(parent)} »", library.author) as op:
            there = things.made(parent)
            for t in added:
                library.engine.link(ALSO_IN, t.id, there)
        return Change(added[0].id, op)

    @verb("Ne plus mettre aussi dans", ASubject("parent", "une catégorie", "things"))
    def not_also_in(self, library: Library, objects: list[str], parent: str) -> Change:
        """No longer there as well: it stays in its own place."""
        things, engine = library.things, library.engine
        there = things.of(parent)
        links = [link for o in objects for link in engine.links(ALSO_IN, source=o)
                 if there is not None and link.target == there.id]
        if not links:
            return NOTHING
        with engine.operation(f"Retirer de « {there.name} »", library.author) as op:
            for link in links:
                engine.unlink(link.id)
        return Change(links[0].source, op)

    @staticmethod
    def _refuse_circle(things, thing, parent: str) -> None:
        if parent in things.categories.below(thing.key):
            raise Refused(f"« {thing.name} » ne peut pas aller sous « {things.name_of(parent)} », "
                          "qui est déjà dedans." if parent != thing.key else
                          f"« {thing.name} » ne peut pas aller sous elle-même.")


THING = Thing()
