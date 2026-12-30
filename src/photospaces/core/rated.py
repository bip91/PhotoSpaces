"""How much one likes it: the trait ``Rateable``, 0 to 3 stars.

No Qt.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from photospaces.engine import Field, Trait
from photospaces.engine.model import verb

from .collections import Change
from .parameters import OneOf

if TYPE_CHECKING:
    from .library import Library

STARS = 3  # The most one can give.


def _said(stars: int) -> str:
    return f"{stars} étoile{'s' if stars > 1 else ''}" if stars else "aucune étoile"


class Rateable(Trait):
    kind = "marks"

    def __init__(self) -> None:
        super().__init__("Rateable", (
            Field("rating", "int", indexed=True, data="stars", label="Note",
                  words=("note", "notes", "etoile", "etoiles", "prefere", "preferees", "favori", "favoris")),))

    @staticmethod
    def stars(rating: int | None) -> int:
        """0 to 3 stars; a higher rating (the POC's ★ was 5, xmp:Rating goes to 5) counts as 3."""
        return min(rating or 0, STARS)

    @verb("Noter", OneOf("stars", "le nombre d'étoiles", lambda: {n: _said(n) for n in range(STARS, -1, -1)}, int))
    def rate(self, library: Library, objects: list[str], stars: int) -> Change:
        """From 0 (no star) to 3."""
        stars = max(0, min(STARS, stars))
        changed = [o for o in objects if self.stars(library.engine.get(o).attributes.get("rating")) != stars]
        if not changed:
            return Change("", None)
        with library.engine.operation(f"Note : {_said(stars)}" if stars else "Retrait de la note",
                                      library.author) as op:
            for o in changed:
                library.engine.update(o, {"rating": stars or None}, expected_rev=library.engine.get(o).rev)
        return Change("", op)


RATEABLE = Rateable()
