"""Things the photos show (docs/05, A16; « Objets » of the tab
« Étiquettes »): facts of the universe, the person's confirmation of what
the object recogniser proposed (core/objects.py).

A thing is a subject under « Objets », the node that carries the role
« Objet » (its children get the trait Thing, the photos linked to them the
trait Shows). It keeps the recogniser's key for it (``recognised``: « boat »),
so it is found again whatever the person renames it. « C'est un bateau »
links the photo by « tagged »; « Pas un bateau » by « rejected »: it is not
proposed there again. One operation each, undone by ``engine.undo``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from .collections import Change
from .people import REJECTED, TAGGED, SubjectStore


@dataclass(frozen=True)
class ThingSubject:
    id: str
    name: str
    recognised: str = ""  # The recogniser's key (core/objects.Thing.key), if it proposed it.


class ThingStore(SubjectStore):
    role = "Objet"
    root_name = "Objets"

    def _subject(self, node_id: str, attributes: dict) -> ThingSubject:
        return ThingSubject(node_id, attributes.get("name", ""), attributes.get("recognised", ""))

    def of(self, key: str) -> ThingSubject | None:
        """The thing the recogniser calls ``key``, if the person has confirmed or refused it yet."""
        return next((t for t in self if t.recognised == key), None)

    def _made(self, key: str, name: str) -> str:
        thing = self.of(key)
        return thing.id if thing is not None else self._new(name, {"recognised": key})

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


# -- the views of things: sources of the column, tab « Étiquettes », « Objets » -----------

from collections import Counter  # noqa: E402
from typing import TYPE_CHECKING  # noqa: E402

from .views import BaseSource  # noqa: E402

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library
    from .objects import ObjectRecogniser


def proposals(library: Library, recogniser: ObjectRecogniser) -> dict:
    """What the recogniser proposes that the person has neither confirmed
    nor refused: the elements, by thing key, the likeliest first."""
    said: dict[str, set[str]] = {}
    for thing in library.things:
        if thing.recognised:
            said[thing.recognised] = set(library.things.tagged(thing.id)) | set(library.things.refused(thing.id))
    found: dict[str, list] = {}
    for path, things in recogniser.proposed().items():
        element = library.get(path)
        if element is None:
            continue
        for key, score in things:
            if element.id not in said.get(key, ()):
                found.setdefault(key, []).append((score, element))
    return {key: [e for _, e in sorted(pairs, key=lambda p: (-p[0], p[1].sort_key))]
            for key, pairs in found.items()}


@dataclass(frozen=True)
class ThingsSource(BaseSource):
    """Photos, as the tab « Étiquettes » shows them for things: ``thing``
    None, those proposed to confirm (« À confirmer », each by its likeliest
    thing); a thing's key, those confirmed, then « Peut-être … »."""

    recogniser: ObjectRecogniser = field(compare=False, repr=False, default=None)
    thing: str | None = None
    label: str = "À confirmer"
    container = "Subject"
    keeps_order = True  # Its own order: by thing, then by likelihood.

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
        if self.thing is None:  # Each photo once, under its likeliest thing.
            seen, found = set(), []
            for key in sorted(proposed, key=lambda k: -len(proposed[k])):
                for element in proposed[key]:
                    if element.id not in seen:
                        seen.add(element.id)
                        found.append(element)
                        self._said[element.id] = (0, key, f"Peut-être : {self._name(key)}")
            order = {key: n for n, key in enumerate(sorted(proposed, key=lambda k: -len(proposed[k])))}
            return sorted(found, key=lambda e: order[self._said[e.id][1]])
        subject = library.things.of(self.thing)
        mine = library.elements_of(library.things.tagged(subject.id)) if subject else []
        mine = sorted(mine, key=lambda e: e.sort_key)
        for e in mine:
            self._said[e.id] = (0, self.thing, self._name(self.thing))
        maybe = [e for e in proposed.get(self.thing, ()) if e.id not in self._said]
        for e in maybe:
            self._said[e.id] = (1, self.thing, f"Peut-être : {self._name(self.thing)}")
        return mine + maybe

    @property
    def _said(self) -> dict:
        """Each member's group (made by ``elements``): kept on the source."""
        said = self.__dict__.get("_groups_of")
        if said is None:
            said = {}
            object.__setattr__(self, "_groups_of", said)
        return said

    def proposed_of(self, element) -> str | None:
        """The thing a member is proposed as or shown for (its group)."""
        said = self._said.get(element.id)
        return said[1] if said else None

    def groups(self, members: list) -> list[Group]:
        from .attributes import Group
        found, run = [], []

        def close():
            if run:
                value = self._said[run[0].id]
                found.append(Group(value, list(run), lambda v: (None, v[2])))
                run.clear()
        for m in members:
            if run and self._said.get(m.id) != self._said.get(run[0].id):
                close()
            run.append(m)
        close()
        return found
