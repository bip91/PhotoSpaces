"""Everything that can be done to photos, as a list one can read without a
screen: what the traits of the schema can do (their verbs), what each is given,
what each changes. The menus, « Que faire ? » and later an assistant (docs/07,
« ! », MCP) are ways of asking for one of these gestures; none adds its own.

A gesture works on identities, in one operation of the journal: it is undone
by ``library.undo_operation``. A verb whose arguments cannot be said (a place
found online, a measure of the light) is not in it.

No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from photospaces.engine.model import BoundVerb

from .collections import Change

if TYPE_CHECKING:
    from .library import Library


@dataclass(frozen=True)
class Gesture:
    """One verb of one trait, as it is asked for: « Locatable.locate »."""

    verb: BoundVerb

    @property
    def key(self) -> str:
        return f"{self.verb.trait.name}.{self.verb.name}"

    def described(self) -> dict:
        """What to know to ask for it, in plain values."""
        return {"key": self.key, "label": self.verb.label, "does": self.verb.description,
                "on": self.verb.trait.name,
                "takes": [{"name": p.name, "label": p.label} for p in self.verb.takes]}

    def read(self, library: Library, given: dict) -> tuple:
        """Its arguments, from what was given by name; ``ValueError`` says, in the
        person's words, what is missing, unknown or of no use."""
        takes = self.verb.takes
        if extra := set(given) - {p.name for p in takes}:
            raise ValueError(f"{self.verb.label} ne prend pas : {', '.join(sorted(extra))}")
        found = []
        for p in takes:
            if p.name not in given:
                raise ValueError(f"{self.verb.label} : il manque {p.label}")
            value = p.read(given[p.name])
            p.check(library, value)
            found.append(value)
        return tuple(found)


class Catalogue:
    def __init__(self, library: Library) -> None:
        self.library = library

    def __iter__(self) -> Iterator[Gesture]:
        for trait in self.library.engine.schema.traits.values():
            yield from (Gesture(v) for v in trait.verbs if v.takes is not None)

    def get(self, key: str) -> Gesture:
        found = next((g for g in self if g.key == key), None)
        if found is None:
            raise ValueError(f"« {key} » n'est pas un geste connu")
        return found

    def do(self, key: str, objects: Iterable[str], **given) -> Change:
        """Asked for by its name: nothing is done unless all that is given is right."""
        gesture = self.get(key)
        return gesture.verb(self.library, objects, *gesture.read(self.library, given))
