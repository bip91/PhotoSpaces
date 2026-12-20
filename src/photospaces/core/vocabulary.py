"""Vocabularies and references (docs/05, « Réification », 2).

A vocabulary is a reference outside the universe: entries in a tree, some
under several parents (the categories shipped for objects, later GeoNames
for places, GEDCOM for family events, Wikidata). A node of the tree of
tags keeps a reference to it (``refs``: the vocabulary's name, the key),
one per vocabulary: found again whatever the person renames it. The
vocabulary is consulted by the kind of tag that takes care of the subtree
(core/tags.TagKind); it never holds the person's work.

No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Reference:
    vocabulary: str  # Its name (« categories », « wikidata »).
    key: str


@dataclass(frozen=True)
class Entry:
    key: str  # Stable whatever its name.
    name: str
    parents: tuple[str, ...] = ()  # The first is the one it is shown under first.


class Vocabulary:
    """Entries in a tree, read both ways."""

    name = ""  # Its name in ``refs``.

    def __init__(self, entries: Iterable[Entry]) -> None:
        self._all = {e.key: e for e in entries}
        self._children: dict[str, list[str]] = {}
        for e in self._all.values():
            for parent in e.parents:
                self._children.setdefault(parent, []).append(e.key)
        self._above: dict[str, frozenset[str]] = {}
        self._below: dict[str, frozenset[str]] = {}

    def __iter__(self) -> Iterator:
        return iter(self._all.values())

    def __len__(self) -> int:
        return len(self._all)

    def __contains__(self, key: str) -> bool:
        return key in self._all

    def get(self, key: str):
        return self._all.get(key)

    def roots(self) -> list:
        return [e for e in self._all.values() if not e.parents]

    def children(self, key: str) -> list:
        return [self._all[k] for k in self._children.get(key, ())]

    def ancestors(self, key: str) -> frozenset[str]:
        """Every entry above, by every parent."""
        found = self._above.get(key)
        if found is None:
            found = set()
            for parent in self._all[key].parents if key in self._all else ():
                found |= {parent} | self.ancestors(parent)
            found = self._above[key] = frozenset(found)
        return found

    def below(self, key: str) -> frozenset[str]:
        """The entry and every one under it."""
        found = self._below.get(key)
        if found is None:
            found = {key}
            for child in self._children.get(key, ()):
                found |= self.below(child)
            found = self._below[key] = frozenset(found)
        return found

    def lineage(self, key: str) -> list:
        """From its root down to it, by the first parents."""
        found = []
        entry = self._all.get(key)
        while entry is not None:
            found.append(entry)
            entry = self._all.get(entry.parents[0]) if entry.parents else None
        return found[::-1]

    def finest(self, keys: Iterable[str]) -> list[str]:
        """Those with none of the others under them, in their order."""
        keys = list(dict.fromkeys(keys))
        above = set().union(*(self.ancestors(k) for k in keys)) if keys else set()
        return [k for k in keys if k not in above]
