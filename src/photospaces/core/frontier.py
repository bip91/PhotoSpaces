"""The frontier what goes out passes (docs/08, « Le strict minimum »).

A ``Filter`` says which natures of data pass: what it does not name does not. A
``Frontier`` holds one and is the only door: it takes a production, refuses it if it gives
more than what passes, and reads again what was made before handing it over. Where it
goes then (the clipboard, a folder) is no longer its affair.

Nothing here is kept in the universe: a frontier made for one time. No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from .production import FILE_NAME, PICTURE, Piece, Production


class NotAllowed(Exception):
    """A production gives what the frontier does not let pass."""


@dataclass(frozen=True)
class Filter:
    natures: frozenset[str] = frozenset()

    def passes(self, nature: str) -> bool:
        return nature in self.natures

    def stopped(self, natures: Iterable[str]) -> frozenset[str]:
        return frozenset(n for n in natures if not self.passes(n))


@dataclass(frozen=True)
class Frontier:
    name: str
    out: Filter

    def pass_out(self, production: Production, piece: Piece) -> bytes:
        """``piece`` as ``production`` makes it, if all it gives may go out."""
        if stopped := self.out.stopped(production.gives):
            raise NotAllowed(f"{self.name} : {', '.join(sorted(stopped))}")
        made = production.make(piece)
        production.check(made)
        return made


PHOTO_ONLY = Frontier("Photo seule", Filter(frozenset({PICTURE})))
PHOTO_NAMED = Frontier("Photo et nom du fichier", Filter(frozenset({PICTURE, FILE_NAME})))

__all__ = ["PHOTO_NAMED", "PHOTO_ONLY", "Filter", "Frontier", "NotAllowed"]
