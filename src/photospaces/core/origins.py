"""Where the value of an attribute comes from (docs/05, A14).

Declaring an attribute in the schema does not store its value in the
universe. Each attribute has an origin, registered here by its key
(« Datable.taken_at »):

- a projection: read from the element, which copied it from its file to
  go fast (date, folder, type, name); the file is the reference;
- a fact of the universe: the person's work (rating, albums), found by the
  engine;
- a computation: an analysis of the file (« contient une voiture »), done
  in the background, kept in a cache that can be thrown away; it becomes a
  fact only if the person confirms it.

A condition says which values it accepts; its origin says how to find the
elements that have them: read each element (a projection), or ask for the
set of those that match (a fact, a computation).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from operator import attrgetter
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING

from .elements import Element

if TYPE_CHECKING:
    from .library import Library
    from .search import Condition


class Origin:
    """How the values of one attribute are found."""

    kind = ""  # « projection », « fact », « computed ».

    def members(self, library: Library, condition: Condition) -> frozenset[Path]:
        """The elements here whose value the condition accepts."""
        raise NotImplementedError


@dataclass(frozen=True)
class Projection(Origin):
    """Read from the element (a field it worked out once): one test per
    element, no set to build."""

    read: Callable[[Element], object]
    kind = "projection"

    def members(self, library: Library, condition: Condition) -> frozenset[Path]:
        accepts, read = condition.accepts, self.read
        return frozenset(e.path for e in library.elements() if accepts(read(e)))


@dataclass(frozen=True)
class Fact(Origin):
    """Held by the universe: ``find`` asks the engine for the elements whose
    value the condition accepts (an indexed field, links)."""

    find: Callable[[Library, Condition], frozenset[Path]]
    kind = "fact"

    def members(self, library: Library, condition: Condition) -> frozenset[Path]:
        return self.find(library, condition)


@dataclass(eq=False)
class Computed(Origin):
    """Worked out from the file by ``compute(path)``, in the background (a
    worker thread: it touches neither the library nor the engine), batch
    after batch; the results are kept here, a cache that can be thrown
    away. Until an element is analysed, it matches nothing."""

    label: str  # What the progress bar says (« Analyse des photos »).
    compute: Callable[[Path], object]
    kind = "computed"
    _known: dict[Path, object] = field(default_factory=dict, repr=False)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def pending(self, elements: Iterable[Element]) -> list[Path]:
        """The elements not analysed yet."""
        with self._lock:
            return [e.path for e in elements if e.path not in self._known]

    def apply(self, batch: Iterable[tuple[Path, object]]) -> None:
        """Results of the analysis (on the main thread)."""
        with self._lock:
            self._known.update(batch)

    def known(self, path: Path, default=None):
        with self._lock:
            return self._known.get(path, default)

    def members(self, library: Library, condition: Condition) -> frozenset[Path]:
        accepts = condition.accepts
        with self._lock:
            return frozenset(p for p, value in self._known.items() if accepts(value))


def _rated(library: Library, condition: Condition) -> frozenset[Path]:
    return library.rated(condition.at_least)


def _commented(library: Library, condition: Condition) -> frozenset[Path]:
    accepts = condition.accepts
    return frozenset(e.path for e in library.files_of(i for i, c in library.comments().items() if accepts(c)))


def _in_collection(library: Library, condition: Condition) -> frozenset[Path]:
    from .views import collection_members
    return collection_members(library, condition.collection_id)


def _depicted(library: Library, condition: Condition) -> frozenset[Path]:
    from .naming import depicting
    return frozenset(e.path for e in library.files_of(depicting(library, condition.person_id)))


def _shown(library: Library, condition: Condition) -> frozenset[Path]:
    return frozenset(e.path for e in library.files_of(library.things.tagged_below(condition.thing_id)))


def _tagged(library: Library, condition: Condition) -> frozenset[Path]:
    """A kind of tag's subject and those under it (core/search.TagCriterion)."""
    kind = library.tags.get(condition.kind)
    found = kind.tagged_below(condition.subject_id) if kind is not None else []
    return frozenset(e.path for e in library.files_of(found))


ORIGINS: dict[str, Origin] = {
    "Datable.taken_at": Projection(attrgetter("day")),
    "Stored.folder": Projection(attrgetter("path")),
    "Stored.type": Projection(attrgetter("kind", "extension")),
    "Stored.filename": Projection(attrgetter("folded_name")),
    "Captured.camera": Projection(attrgetter("camera")),
    "Rateable.rating": Fact(_rated),
    "Commentable.comment": Fact(_commented),
    "Member.collections": Fact(_in_collection),
    "Depicts.people": Fact(_depicted),
    "Shows.things": Fact(_shown),
    "Located.places": Fact(_tagged),
    "Happened.events": Fact(_tagged),
}


def register(key: str, origin: Origin) -> None:
    """Where the values of attribute ``key`` come from (a new analysis)."""
    ORIGINS[key] = origin


def origin_of(key: str) -> Origin:
    if key not in ORIGINS:
        raise KeyError(f"no origin for the attribute {key!r} (core/origins.register)")
    return ORIGINS[key]


__all__ = ["Computed", "Fact", "ORIGINS", "Origin", "Projection", "origin_of", "register"]
