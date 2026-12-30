"""What one does to a thing one named, not to photos: an album, a rule, a
person, a place, an event. The traits ``Named`` (called otherwise),
``Removable`` (made by the person: it can go, its photos stay), ``Person``
and ``Event`` (their dates, who an event is about).

Their verbs take the identities of these objects, as the others take photos.

No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from functools import cached_property
from typing import TYPE_CHECKING

from photospaces.engine import Field, Trait
from photospaces.engine.model import verb

from .collections import Change
from .parameters import ADay, AName, APeriod, ASubject, OneOf, Refused, Somewhere

if TYPE_CHECKING:
    from .library import Library

COLLECTIONS = ("Album", "SavedSearch")


class OfSubjects(Trait):
    """Their verbs change the objects themselves: who shows that kind is told."""

    def changed(self, library: Library, objects: list[str]) -> str:
        """What changes with it: collections, or the kind of tags it is of."""
        for o in objects:
            obj = library.engine.get(o)
            if obj is not None:
                return "collections" if obj.type in COLLECTIONS else library.tags.kind_of(o).key
        return ""


class Named(OfSubjects):
    """What the application named (« Toutes les photos », « Lieux ») keeps its name."""

    def carried(self, engine, objects: Iterable[str]) -> list[str]:
        return [o for o in super().carried(engine, objects) if not self.given(engine, engine.get(o))]

    @staticmethod
    def given(engine, obj) -> bool:
        """The name came with it: the space, its standard containers, a kind of tags."""
        return obj.id in (engine.universe, engine.space) or "name" in (engine.schema.types[obj.type].standard or ()) \
            or bool(obj.attributes.get("roles"))

    def __init__(self) -> None:
        super().__init__("Named", (Field("name", "text", indexed=True),))

    @verb("Renommer", AName("name", "le nouveau nom"))
    def rename(self, library: Library, objects: list[str], name: str) -> Change:
        engine, name = library.engine, name.strip()
        renamed = [o for o in objects if engine.get(o).attributes.get("name") != name]
        if not name or not renamed:
            return Change("", None)
        with engine.operation(f"Renommer « {name} »", library.author) as op:
            for o in renamed:
                engine.update(o, {"name": name}, expected_rev=None)
        return Change(renamed[0], op)


class Removable(OfSubjects):
    """Made by the person: a mistake, a name given twice. What the application
    brought (the kinds of tags, the categories, « Toutes les photos ») is not."""

    def __init__(self) -> None:
        super().__init__("Removable")

    def carried(self, engine, objects: Iterable[str]) -> list[str]:
        return [o for o in super().carried(engine, objects) if self.removable(engine, o)]

    @staticmethod
    def removable(engine, object_id: str) -> bool:
        from .categories import Categories
        from .events import EventKinds
        node = engine.subjects.get(object_id)
        return node is None or (not node.attributes.get("roles")
                                and not {Categories.name, EventKinds.name} & set(node.attributes.get("refs") or ()))

    @verb("Supprimer")
    def delete(self, library: Library, objects: list[str]) -> Change:
        """It alone: no photo is touched, only no longer said to be there; what it
        held (the places in a place) goes one level up."""
        engine = library.engine
        if not objects:
            return Change("", None)
        names = ", ".join(f"« {engine.get(o).attributes.get('name', '')} »" for o in objects)
        with engine.operation(f"Supprimer {names}", library.author) as op:
            for o in objects:
                parent = engine.subjects[o].parent if o in engine.subjects else None
                for child in list(engine.children.get(o, ())):
                    engine.move(child, parent)
                for nature in engine.schema.links:  # Whatever is said of it.
                    for link in engine.links(nature, target=o) + engine.links(nature, source=o):
                        engine.unlink(link.id)
                engine.delete(o)
        return Change("", op)


class Movable(OfSubjects):
    """In a tree the person arranges: a place in a place, an event in an event or under
    its category, a category under another. Each kind of tag says where (core/tags.TagKind)."""

    def __init__(self) -> None:
        super().__init__("Movable")

    @verb("Déplacer vers", Somewhere("parent", "où le mettre"))
    def move(self, library: Library, objects: list[str], parent: str) -> Change:
        """Under that one, and nowhere else any more; what it holds follows. Empty: at the top."""
        kinds = {o: library.tags.kind_of(o) for o in objects}
        for o, kind in kinds.items():
            if not kind.may_move(o) or (parent and parent != kind.above(o)
                                        and parent not in dict(kind.may_go(library, o))):
                raise Refused(f"« {kind.get(o).name} » ne peut pas aller là.")
        moved = [o for o in objects if library.engine.get(o) and not self._there(library, o, parent)]
        if not moved:
            return Change("", None)
        names = ", ".join(kinds[o].get(o).name for o in moved)
        with library.engine.operation(f"Déplacer « {names} »", library.author) as op:
            for o in moved:
                kinds[o].put(o, parent)
        return Change(moved[0], op)

    @staticmethod
    def _there(library: Library, o: str, parent: str) -> bool:
        return about(library, o).at_top if not parent else library.tags.kind_of(o).above(o) == parent


class Person(OfSubjects):
    """``born``, ``died``: no longer written (2026-12-20): a birth is an event (core/events),
    fed and kept up to date by other tools too; read only if a universe had them."""

    def __init__(self) -> None:
        super().__init__("Person", (Field("born", "date", indexed=True), Field("died", "date"), Field("full_name")))

    def changed(self, library: Library, objects: list[str]) -> str:
        return "events"  # Her birth is one.

    @verb("Date de naissance", ADay("day", "le jour de sa naissance"))
    def set_born(self, library: Library, objects: list[str], day: date) -> Change:
        """The day her birth event happened (one person at a time)."""
        person = library.people.get(objects[0]) if objects else None
        return library.events.set_born(person.id, day, person.name) if person is not None else Change("", None)


def _roles() -> dict[str, str]:
    from .events import ROLES
    return ROLES


class Event(OfSubjects):
    """Its dates, if said (a genealogy imported, an event without a photo); else they are read from its photos."""

    def __init__(self) -> None:
        super().__init__("Event", (Field("start", "date"), Field("end", "date")))

    @verb("Dates", APeriod("period", "ses dates"))
    def set_dates(self, library: Library, objects: list[str], period: tuple[date, date] | None) -> Change:
        """From one day to another; none: read from its photos again."""
        return library.events.set_dates(objects[0], *(period or (None, None))) if objects else Change("", None)

    @verb("Ajouter une personne", ASubject("person", "une personne", "people"), OneOf("role", "à quel titre", _roles))
    def involve(self, library: Library, objects: list[str], person: str, role: str = "principal") -> Change:
        """Someone it is about, as what."""
        return library.events.involve(objects[0], person, role) if objects else Change("", None)


NAMED = Named()
REMOVABLE = Removable()
MOVABLE = Movable()
PERSON = Person()
EVENT = Event()


# -- one of them, as it is now ------------------------------------------------------------


class About:
    """What is said now of one of these objects: what its verbs are offered by,
    and start from. Worked out when read."""

    what = "l'objet"  # « Supprimer l'album « Été » ».

    def __init__(self, library: Library, object_id: str) -> None:
        self.library, self.id = library, object_id
        self.name = library.engine.get(object_id).attributes.get("name", "")

    @cached_property
    def traits(self) -> frozenset[str]:
        engine = self.library.engine
        found = frozenset(p.trait for p in engine.traits_of(self.id)
                          if engine.schema.traits[p.trait].carried(engine, [self.id]))
        return found if "Movable" not in found or self.kind.may_move(self.id) else found - {"Movable"}

    @property
    def kind(self):
        """What takes care of it, if it is a subject (core/tags.TagKind)."""
        return self.library.tags.kind_of(self.id)

    @cached_property
    def places(self) -> tuple[tuple[str, str], ...]:
        """What it may be put under, (key, title)."""
        return self.kind.may_go(self.library, self.id)

    @property
    def at_top(self) -> bool:
        return not self.kind.above(self.id)

    @cached_property
    def photos(self) -> int | None:
        """How many photos it is said of; None: not known without looking for them (a rule)."""
        return len(set(self.library.tags.kind_of(self.id).tagged_below(self.id)))


class AboutCollection(About):
    @cached_property
    def collection(self):
        return self.library.collections.get(self.id)

    @property
    def what(self) -> str:
        return "l'album" if self.collection.is_album else "la règle"

    @cached_property
    def photos(self) -> int | None:
        return len(self.library.elements_of(self.collection.members)) if self.collection.is_album else None

    @property
    def views(self) -> tuple[str, ...]:
        """The presentations kept of it (« slideshow », « book »)."""
        return tuple(self.collection.views)


class AboutPerson(About):
    what = "la personne"

    @property
    def born(self) -> date | None:
        return self.library.events.born(self.id)


class AboutPlace(About):
    what = "le lieu"

    @property
    def on_a_map(self) -> bool:
        return self.library.places.on_a_map(self.id)

    @property
    def ranked(self) -> bool:
        """In its place in the base (its country, its region)."""
        return bool(self.library.places.get(self.id).level)


class AboutEvent(About):
    what = "l'événement"

    @property
    def period(self) -> tuple[date, date] | None:
        """Its dates, if said (not those read from its photos)."""
        event = self.library.events.get(self.id)
        if not event.start:
            return None
        return date.fromisoformat(event.start), date.fromisoformat(event.end or event.start)


class AboutCategory(About):
    """A category of the things photos show: one that came with the application may
    have no node yet; it is known by its key then."""

    what = "la catégorie"

    def __init__(self, library: Library, object_id: str) -> None:
        things = library.things
        node = things.get(object_id) or things.of(object_id)
        self.library = library
        self.key = node.key if node is not None else object_id
        self.id = node.id if node is not None else object_id
        self.name = things.name_of(self.key)

    @cached_property
    def traits(self) -> frozenset[str]:
        return super().traits if self.id in self.library.engine.subjects else frozenset({"Named", "Movable", "Thing"})

    @property
    def kind(self):
        return self.library.things

    @cached_property
    def photos(self) -> int | None:
        return super().photos if self.id in self.library.engine.subjects else 0

    @cached_property
    def also_places(self) -> tuple[tuple[str, str], ...]:
        """Those it may go under as well: where it is not."""
        parents = self.library.things.categories.get(self.key).parents
        return tuple(p for p in self.places if p[0] not in parents)

    @property
    def at_top(self) -> bool:
        return not self.library.things.categories.get(self.key).parents

    @cached_property
    def also(self) -> tuple[tuple[str, str], ...]:
        """Where the person put it as well."""
        from photospaces.engine import ALSO_IN
        things = self.library.things
        if things.get(self.id) is None:
            return ()
        return tuple((t.key, t.name) for link in self.library.engine.links(ALSO_IN, source=self.id)
                     if (t := things.get(link.target)) is not None)


KINDS = {"things": AboutCategory, "people": AboutPerson, "places": AboutPlace, "events": AboutEvent}


def about(library: Library, object_id: str | None) -> About | None:
    """One of these objects, if it is still there."""
    if object_id and object_id in library.things.categories:  # By its key: it may have no node yet.
        return AboutCategory(library, object_id)
    obj = library.engine.get(object_id) if object_id else None
    if obj is None:
        return None
    if obj.type in COLLECTIONS:
        return AboutCollection(library, object_id)
    kind = library.tags.kind_of(object_id).key if object_id in library.engine.subjects else ""
    return KINDS.get(kind, About)(library, object_id)
