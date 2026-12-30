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
« C'est : Oiseaux » links the photo by « tagged »; « Pas : Oiseaux » by
« rejected »: nothing under it is proposed there again. One operation each,
undone by ``engine.undo``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from .categories import Categories
from .collections import Change
from .people import REJECTED
from .tags import TAGGED, TagKind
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

    def first_source(self, recogniser):
        return ThingsSource(recogniser, None, "À confirmer")

    def column(self, library, recogniser) -> list:
        from .containers import things_column
        return things_column(library, recogniser)

    def legacy_refs(self, attributes: dict) -> dict | None:
        """The first version kept the recogniser's key (« bird ») in ``recognised``."""
        old = attributes.get("recognised")
        if not old:
            return None
        return {"recognised": None, "refs": {**attributes.get("refs", {}), Categories.name: LEGACY.get(old, old)}}

    def confirm(self, key: str, name: str, elements: Iterable[str], by: str | None = None) -> Change:
        """« C'est un bateau »: these photos show it (a refusal goes); ``by``:
        what proposed it, if the person confirmed a proposal (provenance)."""
        elements = list(dict.fromkeys(elements))
        with self.engine.operation(f"C'est : {name}", self.author) as op:
            thing_id = self._made(key, name)
            known = set(self.tagged(thing_id))
            for link in self.engine.links(REJECTED, target=thing_id):
                if link.source in elements:
                    self.engine.unlink(link.id)
            for element in elements:
                if element not in known:
                    self.engine.link(TAGGED, element, thing_id, {"by": by} if by else None)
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

    def said(self) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
        """What the person said, by element: the categories confirmed, the
        categories refused (their keys)."""
        confirmed: dict[str, set[str]] = {}
        refused: dict[str, set[str]] = {}
        for thing in self:
            if thing.key:
                for e in self.tagged(thing.id):
                    confirmed.setdefault(e, set()).add(thing.key)
                for e in self.refused(thing.id):
                    refused.setdefault(e, set()).add(thing.key)
        return confirmed, refused


# -- the views of things: sources of the column, tab « Étiquettes », « Objets » -----------

from typing import TYPE_CHECKING  # noqa: E402

from .views import BaseSource  # noqa: E402

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library
    from .objects import ObjectRecogniser


def proposals(library: Library, recogniser: ObjectRecogniser) -> dict:
    """What to propose on each photo, the person's word taken: nothing under
    a category refused, nothing above or at one confirmed (something finer
    may be); of what is left, the finest. By element, the likeliest first
    (core/proposals.Proposal)."""
    said = library.things.said()
    found, seen = {}, set()
    for path, likely in recogniser.proposed().items():
        element = library.get(path)
        if element is None or element.id in seen:  # Another file of the same photo.
            continue
        seen.add(element.id)
        made = _proposed(library, recogniser, element, likely, said)
        if made:
            found[element] = made
    return found


def proposals_of(library: Library, recogniser: ObjectRecogniser, element) -> list:
    """What to propose on one photo (its sheet), as ``proposals``."""
    proposed = recogniser.proposed()
    files = [element, *library.files_of([element.id])]  # Any file of the photo.
    likely = next((proposed[e.path] for e in files if e.path in proposed), None)
    return _proposed(library, recogniser, element, likely, library.things.said()) if likely else []


def _proposed(library, recogniser, element, likely, said) -> list:
    from .proposals import Proposal
    categories = library.things.categories
    confirmed, refused = said
    no = set().union(*(categories.below(k) for k in refused.get(element.id, ())))
    for k in confirmed.get(element.id, ()):
        no |= {k} | categories.ancestors(k)
    score = dict(likely)
    keys = categories.finest(k for k, _ in sorted((kv for kv in likely if kv[0] not in no),
                                                  key=lambda kv: -kv[1]))
    return [Proposal(element, k, categories.get(k).name, score[k], recogniser.provenance) for k in keys]


def shown(library: Library, recogniser: ObjectRecogniser) -> dict:
    """Each element the column counts, with its categories: those confirmed
    and those proposed (only these; their parents count them by ``below``)."""
    confirmed, _ = library.things.said()
    found = {e: [p.subject for p in made] for e, made in proposals(library, recogniser).items()}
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
            for element, made in proposed.items():
                by_key.setdefault(made[0].subject, []).append(element)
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
        for element, made in proposed.items():
            keys = [p.subject for p in made]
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
