"""What a verb is given besides the objects (« Localiser » : a place), said by
the verb itself: ``@verb("Localiser", ASubject("place", "un lieu", "places"))``.
A menu, a field, an assistant can then offer its values, read one that comes
as text, and refuse what it does not take, without knowing the verb.

No Qt.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING

from photospaces.engine.model import Parameter

if TYPE_CHECKING:
    from .library import Library


class Refused(ValueError):
    """What was asked makes no sense now (a category under itself): why, in the person's words."""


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


class Somewhere(Parameter):
    """Where a subject goes in its tree: another's key, or empty, the top. What it may be
    depends on the subject (core/tags.TagKind.may_go): the verb refuses what makes no sense."""

    def read(self, value) -> str:
        return str(value or "")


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


class AText(Parameter):
    """Words, as many as one likes; none too."""

    def read(self, value) -> str:
        return str(value or "").strip()


class ADay(Parameter):
    """A day, as one writes it: « 14/06/1975 », « 14 juin 1975 »."""

    def read(self, value) -> date:
        from .events import parse_day
        day = value if isinstance(value, date) else parse_day(str(value))
        if day is None:
            raise ValueError(f"« {value} » n'est pas une date comprise.\nPar exemple : 14/06/1975, ou 14 juin 1975.")
        return day


class APeriod(Parameter):
    """A day, or from one to another: « 14/07/2024 – 20/07/2024 »; empty: none."""

    def read(self, value) -> tuple[date, date] | None:
        from .events import parse_period
        if value is None or isinstance(value, tuple):
            return value
        if not str(value).strip():
            return None
        period = parse_period(str(value))
        if period is None:
            raise ValueError(f"« {value} » n'est pas une date comprise.\n"
                             "Par exemple : 14/07/2024, ou 14/07/2024 – 20/07/2024.")
        return period
