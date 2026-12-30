"""What a verb is given besides the objects (« Localiser » : a place), said by
the verb itself: ``@verb("Localiser", ASubject("place", "un lieu", "places"))``.
A menu, a field, an assistant can then offer its values, read one that comes
as text, and refuse what it does not take, without knowing the verb.

No Qt.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from photospaces.engine.model import Parameter

if TYPE_CHECKING:
    from .library import Library


class Among(Parameter):
    """One of the things known here: its key, never its name (two places may share one)."""

    def values(self, library: Library) -> tuple[tuple[str, str], ...]:
        """(key, name), the last used first."""
        raise NotImplementedError

    def check(self, library: Library, value) -> None:
        if value not in {key for key, _ in self.values(library)}:
            raise ValueError(f"{self.label} : « {value} » n'est pas connu")


class ASubject(Among):
    """A person, a place, an event, a category: of a kind of tags (core/tags)."""

    def __init__(self, name: str, label: str, kind: str) -> None:
        super().__init__(name, label)
        self.kind = kind

    def values(self, library: Library) -> tuple[tuple[str, str], ...]:
        return library.tags.get(self.kind).known(library)


class AnAlbum(Among):
    def values(self, library: Library) -> tuple[tuple[str, str], ...]:
        return tuple((a.id, a.name) for a in library.collections.latest_albums())


class OneOf(Among):
    """A short list, always the same: « Noir et blanc », « à gauche »."""

    def __init__(self, name: str, label: str, of: Callable[[], dict], read: Callable = str) -> None:
        super().__init__(name, label)
        self.of, self._read = of, read

    def read(self, value):
        try:
            return self._read(value)
        except (TypeError, ValueError):
            raise ValueError(f"{self.label} : « {value} » ne va pas") from None

    def values(self, library: Library) -> tuple:
        return tuple(self.of().items())


class AName(Parameter):
    """A name to give to what is made."""

    def read(self, value) -> str:
        name = str(value).strip()
        if not name:
            raise ValueError(f"{self.label} : il faut un nom")
        return name
