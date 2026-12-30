"""In the person's albums: the trait ``Member``. The albums themselves, and
the rules, are core/collections.

No Qt.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from photospaces.engine import Field, Trait
from photospaces.engine.model import verb

from .collections import Change
from .parameters import AName, AnAlbum

if TYPE_CHECKING:
    from .library import Library


class Member(Trait):
    kind = "collections"

    def __init__(self) -> None:
        super().__init__("Member", (  # Links (``contains``) and rules, not a stored field.
            Field("collections", "list", data="collection", label="Collection", stored=False,
                  words=("collection", "collections", "album", "albums", "regle", "regles")),))

    @verb("Ajouter à un album", AnAlbum("album", "un album"))
    def add(self, library: Library, objects: list[str], album: str) -> Change:
        """At its end; those already in it stay where they are."""
        return library.collections.add(album, objects)

    @verb("Nouvel album", AName("name", "le nom de l'album"))
    def add_to_new(self, library: Library, objects: list[str], name: str) -> Change:
        """In an album made for them."""
        return library.collections.create_album(name, objects)

    @verb("Retirer de l'album", AnAlbum("album", "un album"))
    def take_out(self, library: Library, objects: list[str], album: str) -> Change:
        """They stay everywhere else."""
        return library.collections.remove(album, objects)


MEMBER = Member()
