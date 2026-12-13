"""Views: a source plus a filter.

A view shows the content of its source; an element leaves a view only when
it stops belonging to that source.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Protocol

from .elements import Element
from .library import Library
from .paths import within
from .search import Query


class Source(Protocol):
    label: str

    def elements(self, library: Library) -> Iterable[Element]: ...


@dataclass(frozen=True)
class AllSource:
    label: str = "Toutes les photos"

    def elements(self, library: Library) -> Iterable[Element]:
        return library.elements()


@dataclass(frozen=True)
class CheckedSource:
    """« Photos cochées »: the selection is a view like any other."""

    label: str = "Photos cochées"

    def elements(self, library: Library) -> Iterable[Element]:
        return library.checked()


@dataclass(frozen=True)
class RecentSource:
    """« Derniers ajouts »: files copied in the last ``days`` days."""

    days: int = 30
    label: str = "Derniers ajouts"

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

    def elements(self, library: Library) -> Iterable[Element]:
        if self.recursive:
            inside = within(self.folder)
            return [e for e in library.elements() if inside(e.path)]
        return [e for e in library.elements() if e.folder == self.folder]


@dataclass(frozen=True)
class TrashSource:
    label: str = "Corbeille"

    def elements(self, library: Library) -> Iterable[Element]:
        return [element for _, element in library.trashed()]


@dataclass(frozen=True)
class CollectionSource:
    """An album (its photos) or a rule (the photos its criteria find)."""

    collection_id: str
    label: str = "Collection"

    def elements(self, library: Library) -> Iterable[Element]:
        collection = library.collections.get(self.collection_id)
        if collection is None:
            return []
        if collection.is_album:
            return [e for e in map(library.get, collection.paths) if e is not None]
        base = {"recent": RecentSource(), "checked": CheckedSource()}.get(collection.base, AllSource())
        return [e for e in base.elements(library) if collection.query.matches(e)]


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
        found = [e for e in self.source.elements(library) if self.query.matches(e)]
        found.sort(key=lambda e: (e.date, e.name), reverse=self.newest_first)
        return found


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
