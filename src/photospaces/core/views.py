"""Views: a source plus a filter.

A view shows the content of its source; an element leaves a view only when
it stops belonging to that source.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from operator import attrgetter
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from .elements import Element
from .paths import within
from .search import Query

if TYPE_CHECKING:
    from .library import Library


class Source(Protocol):
    """What a container gives: its members now. ``key`` names it in the
    left column."""

    label: str

    @property
    def key(self) -> str: ...

    def elements(self, library: Library) -> Iterable[Element]: ...


@dataclass(frozen=True)
class AllSource:
    label: str = "Toutes les photos"
    key = "all"

    def elements(self, library: Library) -> Iterable[Element]:
        return library.elements()


@dataclass(frozen=True)
class CheckedSource:
    """« Photos cochées »: the selection is a view like any other."""

    label: str = "Photos cochées"
    key = "checked"

    def elements(self, library: Library) -> Iterable[Element]:
        return library.checked()


@dataclass(frozen=True)
class RecentSource:
    """« Derniers ajouts »: files copied in the last ``days`` days."""

    days: int = 30
    label: str = "Derniers ajouts"
    key = "recent"

    def elements(self, library: Library) -> Iterable[Element]:
        limit = time.time() - self.days * 86400
        return [e for e in library.elements() if e.added >= limit]


@dataclass(frozen=True)
class FolderSource:
    folder: Path
    recursive: bool = True

    @property
    def label(self) -> str:
        return self.folder.name

    @property
    def key(self) -> str:
        return f"folder:{self.folder}"

    def elements(self, library: Library) -> Iterable[Element]:
        if self.recursive:
            inside = within(self.folder)
            return [e for e in library.elements() if inside(e.path)]
        return [e for e in library.elements() if e.folder == self.folder]


@dataclass(frozen=True)
class TrashSource:
    label: str = "Corbeille"
    key = "trash"

    def elements(self, library: Library) -> Iterable[Element]:
        return [element for _, element in library.trashed()]


@dataclass(frozen=True)
class CollectionSource:
    """An album (its photos) or a rule (the photos its criteria find)."""

    collection_id: str
    label: str = "Collection"

    @property
    def key(self) -> str:
        return f"collection:{self.collection_id}"

    def elements(self, library: Library) -> Iterable[Element]:
        collection = library.collections.get(self.collection_id)
        if collection is None:
            return []
        if collection.is_album:
            return library.elements_of(collection.members)
        if self.collection_id in _resolving:  # A rule that names itself: nothing.
            return []
        _resolving.add(self.collection_id)
        try:
            base = {"recent": RecentSource(), "checked": CheckedSource()}.get(collection.base,
                                                                                AllSource())
            matches = collection.query.bind(lambda cid: collection_members(library, cid)).predicate()
            return [e for e in base.elements(library) if matches(e)]
        finally:
            _resolving.discard(self.collection_id)


_resolving: set[str] = set()  # Rules being evaluated, against loops.


def collection_members(library: Library, collection_id: str) -> frozenset[Path]:
    """The photos of a collection now, for ``Query.bind``."""
    return frozenset(e.path for e in CollectionSource(collection_id).elements(library))


@dataclass(frozen=True)
class View:
    source: Source
    query: Query = field(default_factory=Query)
    newest_first: bool = True

    @property
    def label(self) -> str:
        return self.source.label

    def with_query(self, query: Query) -> View:
        return View(self.source, query, self.newest_first)

    def elements(self, library: Library) -> list[Element]:
        query = self.query.bind(lambda cid: collection_members(library, cid))
        if query:
            matches = query.predicate()
            found = [e for e in self.source.elements(library) if matches(e)]
        else:
            found = list(self.source.elements(library))
        found.sort(key=_by_date, reverse=self.newest_first)
        return found


_by_date = attrgetter("sort_key")


def group_by_day(elements: Iterable[Element]) -> list[tuple[date, list[Element]]]:
    """Consecutive groups by day, keeping the given order."""
    groups: list[tuple[date, list[Element]]] = []
    for element in elements:
        day = element.date.date()
        if groups and groups[-1][0] == day:
            groups[-1][1].append(element)
        else:
            groups.append((day, [element]))
    return groups
