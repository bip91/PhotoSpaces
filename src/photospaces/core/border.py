"""The border what goes out, or comes in, passes (docs/08, « Le strict minimum »).

A ``Filter`` says which natures of data pass: what it does not name does not. A
``Border`` holds one and is the only door: it takes a production, refuses it if it gives
more than what passes, and reads again what was made before handing it over. Where it
goes then (the clipboard, a folder) is no longer its affair. What comes in passes its other
filter, which may also ask: a nature « proposed » waits for the person's answer.

Nothing here is kept in the universe: a border made for one time. No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import Protocol, Self

from .production import FILE_NAME, PICTURE, Piece, Production


FILE = "file"  # A photo's own file, whole, with all it says of itself.
SETTINGS = "settings"  # The files beside it: what other programs, or another PhotoSpaces, made of it.


class NotAllowed(Exception):
    """More is given than the border lets pass."""


class Parcel(Protocol):
    """What comes in: the natures it holds, and itself without some."""

    needs: frozenset[str]  # Without these, it is nothing.

    @property
    def gives(self) -> frozenset[str]: ...

    def without(self, natures: frozenset[str]) -> Self: ...


@dataclass(frozen=True)
class Filter:
    natures: frozenset[str] = frozenset()
    proposed: frozenset[str] = frozenset()  # Does not pass until the person says so.

    def passes(self, nature: str) -> bool:
        return nature in self.natures

    def stopped(self, natures: Iterable[str]) -> frozenset[str]:
        return frozenset(n for n in natures if not self.passes(n))


@dataclass(frozen=True)
class Border:
    name: str
    out: Filter = Filter()
    into: Filter = Filter()

    def pass_out(self, production: Production, piece: Piece) -> bytes:
        """``piece`` as ``production`` makes it, if all it gives may go out."""
        if stopped := self.out.stopped(production.gives):
            raise NotAllowed(f"{self.name} : {', '.join(sorted(stopped))}")
        made = production.make(piece)
        production.check(made)
        return made

    def pass_in[P: Parcel](self, parcel: P) -> P:
        """What of it may come in; the rest stays there."""
        stopped = self.into.stopped(parcel.gives)
        if missing := stopped & parcel.needs:
            raise NotAllowed(f"{self.name} : {', '.join(sorted(missing))}")
        return parcel.without(stopped) if stopped else parcel

    def asks(self, parcels: Iterable[Parcel]) -> dict[str, int]:
        """What to ask before they come in: each nature proposed, on how many."""
        found: dict[str, int] = {}
        for parcel in parcels:
            for nature in parcel.gives & self.into.proposed:
                found[nature] = found.get(nature, 0) + 1
        return found

    def answered(self, accepted: Iterable[str]) -> Border:
        """The same, once the person has answered: only what was proposed may be let in."""
        return replace(self, into=Filter(self.into.natures | (self.into.proposed & frozenset(accepted))))


PHOTO_ONLY = Border("Photo seule", Filter(frozenset({PICTURE})))
PHOTO_NAMED = Border("Photo et nom du fichier", Filter(frozenset({PICTURE, FILE_NAME})))
# In. From her own card or phone, all comes; from a folder, which may be someone else's, what was
# made of the photos elsewhere is asked: a retouch found beside a photo is taken up (core/sidecar).
HER_DEVICE = Border("Son appareil", into=Filter(frozenset({FILE, SETTINGS})))
A_FOLDER = Border("Un dossier", into=Filter(frozenset({FILE}), frozenset({SETTINGS})))
# What she said of her photos elsewhere (core/marks), a Nextcloud, Picasa: each nature is asked.
FAVORITES, COMMENTS, ALBUMS, TAGS = "favorites", "comments", "albums", "tags"
RETOUCHES, FACES = "retouches", "faces"
SAID_BEFORE = Border("Ce qu'elle a déjà dit", into=Filter(
    proposed=frozenset({FAVORITES, COMMENTS, ALBUMS, TAGS, RETOUCHES, FACES})))

__all__ = ["A_FOLDER", "FILE", "HER_DEVICE", "PHOTO_NAMED", "PHOTO_ONLY", "SAID_BEFORE", "SETTINGS", "Filter", "Border", "NotAllowed", "Parcel"]
