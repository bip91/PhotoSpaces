"""Things the photos show (docs/05, A16; « Objets » of the tab
« Étiquettes »): facts of the universe, the person's confirmation of what
the object recogniser proposed (core/objects.py).

The subtree « Objets » is held by its own object, ``ThingStore``: it knows
the vocabulary of categories (core/categories.py) and makes, in the
universe, a category's node under its parent's the first time a photo is
said to show it (« Passereaux » under « Oiseaux » under « Animaux »). A
category is a subject under « Objets », the node that carries the role
« Objet » (its nodes get the trait Thing, the photos linked to them the
trait Shows); it keeps its key in the vocabulary (``recognised``:
« bird.n.01 »), so it is found again whatever the person renames it.
« C'est : Oiseaux » links the photo by « tagged »; « Pas : Oiseaux » by
« rejected »: nothing under it is proposed there again. One operation each,
undone by ``engine.undo``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from .categories import Categories
from .collections import Change
from .objects import LEGACY
from .people import REJECTED
from .tags import TAGGED, TagKind


@dataclass(frozen=True)
class ThingSubject:
    id: str
    name: str
    recognised: str = ""  # Its key in the vocabulary (core/categories.Category.key).


class ThingStore(TagKind):
    """The subtree « Objets »: its categories, as the vocabulary has them
    and as the universe holds them once used."""

    key = "things"
    label = "Objets"
    role = "Objet"
    root_name = "Objets"
    opens_by_click = True

    def first_source(self, recogniser):
        return ThingsSource(recogniser, None, "À confirmer")

    def column(self, library, recogniser) -> list:
        from .containers import things_column
        return things_column(library, recogniser)

    def __init__(self, engine, author: str | None = None, categories: Categories | None = None) -> None:
        super().__init__(engine, author)
        self._categories = categories

    @property
    def categories(self) -> Categories:
        if self._categories is None:
            self._categories = Categories.load()
        return self._categories

    def _subject(self, node_id: str, attributes: dict) -> ThingSubject:
        recognised = attributes.get("recognised", "")
        return ThingSubject(node_id, attributes.get("name", ""), LEGACY.get(recognised, recognised))

    def of(self, key: str) -> ThingSubject | None:
        """The category ``key``, if the universe holds it yet."""
        key = LEGACY.get(key, key)
        return next((t for t in self if t.recognised == key), None)

    def _made(self, key: str, name: str) -> str:
        """Its node, made under its parent's (made too) the first time (in the operation)."""
        key = LEGACY.get(key, key)
        thing = self.of(key)
        if thing is not None:
            return thing.id
        lineage = self.categories.lineage(key)
        if len(lineage) < 2:
            return self._new(name, {"recognised": key})
        parent = self._made(lineage[-2].key, lineage[-2].name)
        return self.engine.create("Subject", {"name": name, "recognised": key}, parent=parent)

    def confirm(self, key: str, name: str, elements: Iterable[str]) -> Change:
        """« C'est un bateau »: these photos show it (a refusal goes)."""
        elements = list(dict.fromkeys(elements))
        with self.engine.operation(f"C'est : {name}", self.author) as op:
            thing_id = self._made(key, name)
            known = set(self.tagged(thing_id))
            for link in self.engine.links(REJECTED, target=thing_id):
                if link.source in elements:
                    self.engine.unlink(link.id)
            for element in elements:
                if element not in known:
                    self.engine.link(TAGGED, element, thing_id)
        return Change(thing_id, op)

    def refuse(self, key: str, name: str, elements: Iterable[str]) -> Change:
        """« Pas un bateau »: these photos do not show it, never proposed again."""
        elements = list(dict.fromkeys(elements))
        with self.engine.operation(f"Pas : {name}", self.author) as op:
            thing_id = self._made(key, name)
            refused = set(self.refused(thing_id))
            for link in self.engine.links(TAGGED, target=thing_id):
                if link.source in elements:
                    self.engine.unlink(link.id)
            for element in elements:
                if element not in refused:
                    self.engine.link(REJECTED, element, thing_id)
        return Change(thing_id, op)

    def refused(self, thing_id: str) -> list[str]:
        return [link.source for link in self.engine.links(REJECTED, target=thing_id)]

    def below(self, thing_id: str) -> set[str]:
        """The nodes of a category and of every one under it: in the universe,
        and those the vocabulary puts there."""
        found = set(self.engine.descendants(thing_id))
        key = self.get(thing_id).recognised if self.get(thing_id) else ""
        if key in self.categories:
            under = self.categories.below(key)
            found |= {t.id for t in self if t.recognised in under}
        return found

    def tagged_below(self, thing_id: str) -> list[str]:
        """The elements that show the category or one under it (« Objet : Animaux »)."""
        return list(dict.fromkeys(e for node in self.below(thing_id) for e in self.tagged(node)))

    def said(self) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
        """What the person said, by element: the categories confirmed, the
        categories refused (their keys)."""
        confirmed: dict[str, set[str]] = {}
        refused: dict[str, set[str]] = {}
        for thing in self:
            if thing.recognised:
                for e in self.tagged(thing.id):
                    confirmed.setdefault(e, set()).add(thing.recognised)
                for e in self.refused(thing.id):
                    refused.setdefault(e, set()).add(thing.recognised)
        return confirmed, refused


# -- the views of things: sources of the column, tab « Étiquettes », « Objets » -----------

from collections import Counter  # noqa: E402
from typing import TYPE_CHECKING  # noqa: E402

from .views import BaseSource  # noqa: E402

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library
    from .objects import ObjectRecogniser


def proposals(library: Library, recogniser: ObjectRecogniser) -> dict:
    """What to propose on each photo, the person's word taken: nothing under
    a category refused, nothing above or at one confirmed (something finer
    may be); of what is left, the finest. By element, the likeliest first."""
    categories = library.things.categories
    confirmed, refused = library.things.said()
    found = {}
    for path, likely in recogniser.proposed().items():
        element = library.get(path)
        if element is None:
            continue
        no = set().union(*(categories.below(k) for k in refused.get(element.id, ())))
        for k in confirmed.get(element.id, ()):
            no |= {k} | categories.ancestors(k)
        keys = [k for k, _ in sorted((kv for kv in likely if kv[0] not in no), key=lambda kv: -kv[1])]
        keys = categories.finest(keys)
        if keys:
            found[element] = keys
    return found


def shown(library: Library, recogniser: ObjectRecogniser) -> dict:
    """Each element the column counts, with its categories: those confirmed
    and those proposed (only these; their parents count them by ``below``)."""
    confirmed, _ = library.things.said()
    found = {e: list(keys) for e, keys in proposals(library, recogniser).items()}
    for element in library.elements_of(list(confirmed)):
        found.setdefault(element, []).extend(confirmed[element.id])
    return found


@dataclass(frozen=True)
class ThingsSource(BaseSource):
    """Photos, as the tab « Étiquettes » shows them for things: ``thing``
    None, those proposed to confirm (« À confirmer », each under its finest
    category); a category's key, its photos and those of every category
    under it, the finest first, each its confirmed then « Peut-être … »."""

    recogniser: ObjectRecogniser = field(compare=False, repr=False, default=None)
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

    def _name(self, key: str) -> str:
        thing = self.recogniser.thing(key)
        return thing.name if thing else key

    def elements(self, library: Library) -> list:
        self._said.clear()
        proposed = proposals(library, self.recogniser)
        if self.thing is None:  # Each photo once, under its likeliest finest category.
            by_key: dict[str, list] = {}
            for element, keys in proposed.items():
                by_key.setdefault(keys[0], []).append(element)
            order = sorted(by_key, key=lambda k: (-len(by_key[k]), fold_name(self._name(k))))
            found = []
            for key in order:
                for element in by_key[key]:
                    self._said[element.id] = (0, key, f"Peut-être : {self._name(key)}")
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
                self._said[element.id] = (rank.get(key, len(rank)), 0, key, self._name(key))
                placed.append(element)
        for element, keys in proposed.items():
            mine = [k for k in keys if k in under]
            if mine and element.id not in self._said:
                key = mine[0]
                self._said[element.id] = (rank.get(key, len(rank)), 1, key, f"Peut-être : {self._name(key)}")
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
