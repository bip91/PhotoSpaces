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
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from .categories import Categories
from .shown import PICTURING
from .tags import REJECTED, TAGGED, TagKind
from .topics import WHAT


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
    topic = WHAT
    relatable = PICTURING
    label = "Objets"
    role = "Objet"
    root_name = "Objets"
    opens_by_click = True

    def __init__(self, engine, author: str | None = None, categories: Categories | None = None) -> None:
        super().__init__(engine, author)
        self._categories = categories

    @property
    def categories(self) -> Categories:
        if self._categories is None:
            self._categories = Categories.load()
        return self._categories

    @property
    def vocabulary(self) -> Categories:
        return self.categories

    def first_source(self):
        return ThingsSource()

    def column(self, library) -> list:
        from .containers import things_column
        return things_column(library)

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

    def sighted(self, library) -> dict:
        """All that is proposed to each photo (core/shown), kept as ``proposals`` are."""
        state = self._state(library)
        if self._sighted[0] != state:
            self._sighted = (state, self.relatable.sighted(library))
        return self._sighted[1]

    def known(self, library) -> tuple[tuple[str, str], ...]:
        """Every category, by name: the vocabulary's, used yet or not."""
        return tuple(sorted(((c.key, c.name) for c in self.categories), key=lambda c: c[1].casefold()))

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
        return f"Objets : {self.label.lower()}" if self.thing is None else f"Objet : {self.label}"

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
            order = sorted(by_key, key=lambda k: (-len(by_key[k]), fold_name(name_of(k))))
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


def fold_name(name: str) -> str:
    from .folding import fold
    return fold(name)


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
