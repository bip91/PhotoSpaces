"""Things the photos show (docs/05, A16; « Objets » of the tab
« Étiquettes »): facts of the universe, the person's confirmation of what
the object recogniser proposed (core/objects.py).

The subtree « Objets » is held by its own object, ``ThingStore``: it knows
the vocabulary of categories (core/categories.py) and makes, in the
universe, a category's node under its parent's the first time a photo is
said to show it (« Passereaux » under « Oiseaux » under « Animaux »). A
category is a subject under « Objets », the node that carries the role
« Objet » (its nodes get the trait Thing, the photos linked to them the
trait Shows); it keeps its reference in the vocabulary (``refs``:
« categories »: « bird.n.01 »), so it is found again whatever the person
renames it.
What one says of a photo with them, what is proposed to it: core/shown.

The person's own categories (« Mésange bleue ») are nodes with no reference:
their key is their identity. ``ThingStore.categories`` is the tree as she has it:
the vocabulary, with her names, her categories, and what she put elsewhere
(core/classed says how); whoever reads it sees one tree.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from photospaces.engine import ALSO_IN

from .ahead import Ahead
from .categories import Categories, Category
from .folding import fold
from .shown import PICTURING
from .tags import REJECTED, TAGGED, Subject, TagKind


# The things of the first version (2026-12-20), before the tree: what the
# person confirmed then gets the reference of these categories, once (``legacy_refs``).
LEGACY = {"sea": "shore.n.01", "mountain": "natural_elevation.n.01", "lake": "shore.n.01",
          "monument": "memorial.n.03", "bridge": "bridge.n.01", "boat": "vessel.n.02", "car": "car.n.01",
          "bike": "bicycle.n.01", "train": "locomotive.n.01", "plane": "aircraft.n.01", "dog": "dog.n.01",
          "cat": "domestic_cat.n.01", "bird": "bird.n.01", "horse": "equine.n.01", "flower": "flower.n.01",
          "meal": "food.n.02", "snow": "geological_formation.n.01", "music": "musical_instrument.n.01"}


NEAR = 12  # So many categories near the one shown, at most.


class ThingStore(TagKind):
    """The subtree « Objets »: its categories, as the vocabulary has them
    (core/categories) and as the universe holds them once used."""

    key = "things"
    relatable = PICTURING
    label = "Objets"
    role = "Objet"
    root_name = "Objets"

    def __init__(self, engine, author: str | None = None, categories: Categories | None = None) -> None:
        super().__init__(engine, author)
        self._categories = categories
        self._ahead = Ahead()

    @property
    def shipped(self) -> Categories:
        """The vocabulary as it came."""
        if self._categories is None:
            self._categories = Categories.load()
        return self._categories

    _hers: tuple = (None, None, None)  # The universe's state, what it says, the tree made of it.

    @property
    def categories(self) -> Categories:
        """The tree as the person has it (made again only when what she says of it changes)."""
        changes = self.engine.changes
        if self._hers[0] != changes:
            entries = self._entries()
            same = self._hers[2] is not None and entries == self._hers[1]
            self._hers = (changes, entries, self._hers[2] if same else Categories(
                ({c.key: c for c in self.shipped} | entries).values()))
        return self._hers[2]

    def _entries(self) -> dict[str, Category]:
        """What the universe says of the tree: each of its nodes, by its key."""
        nodes, root = list(self), self.root()
        key_of = {t.id: t.key for t in nodes}
        also: dict[str, list[str]] = {}
        for source, target in self.engine.pairs(ALSO_IN, key_of) if nodes else ():
            if source in key_of:
                also.setdefault(source, []).append(key_of[target])
        found = {}
        for t in nodes:
            node, came = self.engine.subjects[t.id], self.shipped.get(t.key)
            above = () if node.parent == root else (key_of[node.parent],)
            if came is not None and not node.attributes.get("placed"):
                above = came.parents
            above = tuple(dict.fromkeys((*above, *also.get(t.id, ()))))
            found[t.key] = Category(t.key, t.name, above, came.classes if came else (),
                                    came.proposed if came else True)
        return found

    def _subject(self, node_id: str, attributes: dict) -> Subject:
        """Its key: its reference; one of the person's own, its identity."""
        key = (attributes.get("refs") or {}).get(Categories.name) or node_id
        return Subject(node_id, attributes.get("name", ""), key)

    def is_own(self, key: str) -> bool:
        """Made by the person."""
        return key not in self.shipped and key in self.categories

    def named(self, name: str) -> Category | None:
        """The category so called, whatever its case and accents."""
        wanted = fold(name.strip())
        return next((c for c in self.categories if fold(c.name) == wanted), None)

    def may_move(self, thing: str) -> bool:
        return True

    def _parents(self, thing: str) -> tuple[str, ...]:
        """Of a category, by its key or its node's identity."""
        node = self.get(thing)
        return self.categories.get(node.key if node is not None else thing).parents

    def above(self, thing: str) -> str:
        """The one it is under; one under several is not there alone."""
        parents = self._parents(thing)
        return parents[0] if len(parents) == 1 else ""

    def may_go(self, library, thing: str) -> tuple[tuple[str, str], ...]:
        node = self.get(thing)
        inside, above = self.categories.below(node.key if node is not None else thing), self.above(thing)
        return tuple((k, name) for k, name in self.known(library) if k not in inside and k != above)

    def put(self, node_id: str, parent: str) -> None:
        """There, and nowhere else any more."""
        for link in self.engine.links(ALSO_IN, source=node_id):
            self.engine.unlink(link.id)
        came = self.get(node_id).key in self.shipped
        super().put(node_id, self.made(parent) if parent else "")
        self.engine.update(node_id, {"placed": True if came else None}, expected_rev=None)

    def path(self, key: str) -> str:
        """« Animaux › Oiseaux › Passereaux »."""
        return " › ".join(c.name for c in self.categories.lineage(key))

    def ensured(self, keys: Iterable[str]) -> list[str]:
        """The identities of what one is about to act on: a category that came with the
        application may have no node yet, it gets one (the system's work, not a step to
        undo: it changes nothing one sees). Anything else is given back as it is."""
        def without(key) -> bool:
            return isinstance(key, str) and key in self.shipped and self.of(key) is None

        keys = list(keys)
        if any(map(without, keys)):
            with self.engine.operation("Catégories", self.author, "system"):
                for key in filter(without, keys):
                    self.made(key)
        return [found.id if isinstance(k, str) and k in self.shipped and (found := self.of(k)) else k for k in keys]

    def made_new(self, name: str, parent: str = "") -> str:
        """A category of the person's own, under ``parent`` (its key), else at the top (in the operation)."""
        above = self.made(parent) if parent else self.made_root()
        return self.engine.create("Subject", {"name": name.strip()}, parent=above)

    @property
    def vocabulary(self) -> Categories:
        return self.categories

    def legacy_refs(self, attributes: dict) -> dict | None:
        """The first version kept the recogniser's key (« bird ») in ``recognised``."""
        old = attributes.get("recognised")
        if not old:
            return None
        return {"recognised": None, "refs": {**attributes.get("refs", {}), Categories.name: LEGACY.get(old, old)}}

    def name_of(self, key: str) -> str:
        category = self.categories.get(key)
        return category.name if category is not None else key

    def made(self, key: str) -> str:
        """The node of a category, made at the first photo said to show it (in the operation)."""
        return self._made(key, self.name_of(key))

    _sighted: tuple = (None, {})

    def behind(self, library) -> bool:
        """``sighted`` is still to work out."""
        return self.recogniser is not None and self._sighted[0] != self._state(library)

    def prepare(self, library, seconds: float) -> bool:
        """Works at it ahead of time, for about so long; True once there is nothing left."""
        def steps():
            self._sighted = (state, (yield from self.relatable.sighting(library)))
        state = self._state(library)
        return self._ahead.work(state, steps, seconds)

    def sighted(self, library) -> dict:
        """All that is proposed to each photo (core/shown), kept as ``proposals`` are."""
        state = self._state(library)
        if self._sighted[0] != state:
            self._ahead.drop()
            self._sighted = (state, self.relatable.sighted(library))
        return self._sighted[1]

    def known(self, library) -> tuple[tuple[str, str], ...]:
        """Every category, the vocabulary's, used yet or not: the last said first, then the largest, by name."""
        latest = self.engine.latest(TAGGED)
        said = {t.key: latest.get(t.id, 0) for t in self if t.key}
        return tuple((c.key, c.name) for c in sorted(self.categories,
                                                     key=lambda c: (-said.get(c.key, 0), bool(c.parents), c.name.casefold())))

    def near(self, shown: str | None, proposed: Iterable[str]) -> tuple[tuple[str, str], ...]:
        """The categories likely to be said: around the one ``shown`` (the finer ones, it,
        its parents), else those ``proposed``, each with its parents."""
        categories = self.categories
        if shown in categories:
            keys = [c.key for c in categories.children(shown)] + [shown] + list(categories.get(shown).parents)
        else:
            keys = [k for p in proposed if p in categories for k in (p, *categories.get(p).parents)]
        return tuple((k, categories.get(k).name) for k in list(dict.fromkeys(keys))[:NEAR])

    _said: tuple = (None, ({}, {}))

    def said(self) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
        """What the person said, by element: the categories confirmed, the
        categories refused (their keys); kept until the universe changes."""
        if self._said[0] != self.engine.changes:
            key_of, both = {t.id: t.key for t in self if t.key}, ({}, {})
            for nature, found in zip((TAGGED, REJECTED), both):
                for element, thing in self.engine.pairs(nature, key_of):
                    found.setdefault(element, set()).add(key_of[thing])
            self._said = (self.engine.changes, both)
        return self._said[1]


# -- the views of things: sources of the column, tab « Étiquettes », « Objets » -----------

from typing import TYPE_CHECKING  # noqa: E402

from .views import BaseSource  # noqa: E402

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library


def categories_shown(library: Library) -> dict[str, list[str]]:
    """What the column counts, by element: the categories confirmed and
    those proposed (only these; their parents count them by ``below``)."""
    confirmed, _ = library.things.said()
    found = {e: [p.subject for p in made] for e, made in library.things.sighted(library).items()}
    for element in library.elements_of(list(confirmed)):
        found.setdefault(element.id, []).extend(confirmed[element.id])
    return found


@dataclass(frozen=True)
class ThingsSource(BaseSource):
    """Photos, as the tab « Étiquettes » shows them for things: ``thing``
    None, those proposed to confirm (« À confirmer », each under its finest
    category); a category's key, its photos and those of every category
    under it, the finest first, each its confirmed then « Peut-être … »."""

    thing: str | None = None
    label: str = "À confirmer"
    container = "Subject"
    keeps_order = True  # Its own order: by category, then by likelihood.

    @property
    def key(self) -> str:
        return f"thing:{self.thing}" if self.thing else "things:proposed"

    def tag(self, library: Library) -> str | None:
        return f"Objets : {self.label.lower()}" if self.thing is None else \
            f"Objet : {library.things.name_of(self.thing) if self.thing in library.things.categories else self.label}"

    @property
    def subject(self) -> str | None:
        return self.thing

    def empty_text(self, library: Library) -> str:
        if self.thing:
            return "Aucune photo de ce type pour le moment."
        return ("Rien à confirmer.\nChoisissez « Reconnaître les objets et les lieux… » "
                "pour regarder les photos.")

    def as_rule(self, library: Library, query) -> None:
        return None

    def elements(self, library: Library) -> list:
        self._said.clear()
        proposed, name_of = library.things.sighted(library).values(), library.things.name_of
        if self.thing is None:  # Each photo once, under its likeliest finest category.
            by_key: dict[str, list] = {}
            for made in proposed:
                by_key.setdefault(made[0].subject, []).append(made[0].element)
            order = sorted(by_key, key=lambda k: (-len(by_key[k]), fold(name_of(k))))
            found = []
            for key in order:
                for element in by_key[key]:
                    self._said[element.id] = (0, key, f"Peut-être : {name_of(key)}")
                    found.append(element)
            return found
        categories = library.things.categories
        under = categories.below(self.thing)
        order = _finest_first(categories, self.thing)
        rank = {k: n for n, k in enumerate(order)}
        confirmed, _ = library.things.said()
        placed = []
        for element in library.elements_of(list(confirmed)):
            mine = [k for k in confirmed[element.id] if k in under]
            if mine:
                key = min(mine, key=lambda k: rank.get(k, len(rank)))
                self._said[element.id] = (rank.get(key, len(rank)), 0, key, name_of(key))
                placed.append(element)
        for made in proposed:
            element = made[0].element
            mine = [p.subject for p in made if p.subject in under]
            if mine and element.id not in self._said:
                key = mine[0]
                self._said[element.id] = (rank.get(key, len(rank)), 1, key, f"Peut-être : {name_of(key)}")
                placed.append(element)
        return sorted(placed, key=lambda e: self._said[e.id][:2] + (e.sort_key,))

    @property
    def _said(self) -> dict:
        """Each member's group (made by ``elements``): kept on the source."""
        said = self.__dict__.get("_groups_of")
        if said is None:
            said = {}
            object.__setattr__(self, "_groups_of", said)
        return said

    def proposed_of(self, element) -> str | None:
        """The category a member is shown under (its group), confirmed or proposed."""
        said = self._said.get(element.id)
        return said[-2] if said else None

    def groups(self, members: list) -> list[Group]:
        from .attributes import Group
        found, run = [], []

        def close():
            if run:
                value = self._said[run[0].id]
                found.append(Group(value, list(run), lambda v: (None, v[-1])))
                run.clear()
        for m in members:
            if run and self._said.get(m.id) != self._said.get(run[0].id):
                close()
            run.append(m)
        close()
        return found


def _finest_first(categories: Categories, key: str) -> list[str]:
    """The categories under ``key``, each after those under it, ``key`` last
    (« Passereaux », « Oiseaux d'eau », then « Oiseaux »)."""
    found: list[str] = []

    def walk(k: str) -> None:
        for child in categories.children(k):
            if child.key not in found:
                walk(child.key)
        if k not in found:
            found.append(k)
    walk(key)
    return found
