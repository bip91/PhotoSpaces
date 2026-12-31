"""Edited, never the original: the trait ``Editable`` of a photo, its recipe
and the verbs that change it, on one photo or on many, one operation each.
What a recipe is, and how it is applied, is core/edits.

No Qt.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import TYPE_CHECKING

from photospaces.engine import Field, Trait
from photospaces.engine.model import verb

from .collections import Change
from .edits import EFFECTS, RETIRED, Adjust, Balance, Effect, Recipe
from .parameters import OneOf

if TYPE_CHECKING:
    from .library import Library


LIGHTEN = 30  # One click: what people gave to Picasa's « Fill Light », in the middle (664 photos).


class Editable(Trait):
    """An edit recipe: operations applied when shown."""

    kind = "edits"  # What a change of it changes (quick/controller).

    def __init__(self) -> None:
        super().__init__("Editable", (Field("recipe", "list"),))

    def _edited(self, library: Library, objects: list[str], change: Callable[[str, Recipe], Recipe],
                text: str) -> Change:
        edits = library.edits
        return Change("", edits.put({e.path: change(e.id, edits.of(e)) for e in library.elements_of(objects)}, text))

    @verb("Tourner", OneOf("step", "le sens", lambda: {1: "à droite", -1: "à gauche"}, int))
    def turn(self, library: Library, objects: list[str], step: int) -> Change:
        """A quarter turn: to the right (1), to the left (-1)."""
        return self._edited(library, objects, lambda _, r: r.turned(step),
                            "Tourner à gauche" if step < 0 else "Tourner à droite")

    @verb("Miroir")
    def mirror(self, library: Library, objects: list[str]) -> Change:
        return self._edited(library, objects, lambda _, r: r.mirrored(), "Miroir")

    @verb("Correction automatique", None)
    def correct(self, library: Library, objects: list[str], measured: Mapping[str, Balance]) -> Change:
        """Each its own balance, measured on it (core/edits.measure_balance: read in a
        worker thread); one without is left as it is."""
        return self._edited(library, objects, lambda o, r: r.with_operation(measured[o]) if o in measured else r,
                            "Correction automatique")

    @verb("Éclaircir les ombres")
    def lighten(self, library: Library, objects: list[str]) -> Change:
        """The dark parts alone; again: a little more."""
        def lit(_, recipe: Recipe) -> Recipe:
            now = recipe.get("adjust") or Adjust()
            return recipe.with_operation(replace(now, shadows=now.shadows + LIGHTEN))
        return self._edited(library, objects, lit, "Éclaircir les ombres")

    @verb("Effet", OneOf("name", "un effet", lambda: {k: n for k, (n, _) in EFFECTS.items() if k not in RETIRED}
                               | {"": "Aucun effet"}))
    def effect(self, library: Library, objects: list[str], name: str) -> Change:
        """An effect at full strength; « »: none."""
        op = Effect(name) if name else None
        return self._edited(library, objects, lambda _, r: r.with_operation(op) if op else r.without("effect"),
                            op.label if op else "Aucun effet")

    @verb("Revenir à l'original")
    def restore(self, library: Library, objects: list[str]) -> Change:
        return self._edited(library, objects, lambda *_: Recipe(), "Revenir à l'original")


EDITABLE = Editable()
