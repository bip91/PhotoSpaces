"""A vocabulary of categories in a tree (docs/05, A16, « Les catégories des
objets »): « Animaux › Oiseaux › Passereaux ». A category has one parent or
more (« Chiens » is under « Mammifères » and « Animaux domestiques »), and
gathers some of a recogniser's classes (ImageNet's, by their numbers).

The tree that ships, ``data/categories.json``, is made once by
tools/build_categories.py from WordNet (Princeton) and the French WOLF
(CeCILL-C): see ``data/CATEGORIES-NOTICE.txt``. It is a starting point, not
the person's work: what she confirms lives in the universe (core/things.py).
No Qt.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(__file__).parent / "data" / "categories.json"


@dataclass(frozen=True)
class Category:
    key: str  # Stable whatever its name: a WordNet synset (« bird.n.01 ») or a word.
    name: str
    parents: tuple[str, ...] = ()  # The first is the one it is shown under first.
    classes: tuple[int, ...] = ()  # The recogniser's classes it gathers itself (not its children's).
    proposed: bool = True  # False: a catch-all (« Objets »), never proposed alone.


class Categories:
    """The categories, their tree read both ways."""

    def __init__(self, categories: Iterable[Category]) -> None:
        self._all = {c.key: c for c in categories}
        self._children: dict[str, list[str]] = {}
        for c in self._all.values():
            for parent in c.parents:
                self._children.setdefault(parent, []).append(c.key)
        self._above: dict[str, frozenset[str]] = {}
        self._below: dict[str, frozenset[str]] = {}

    @classmethod
    def load(cls, path: Path = DATA) -> Categories:
        return _loaded(path)

    def __iter__(self) -> Iterator[Category]:
        return iter(self._all.values())

    def __len__(self) -> int:
        return len(self._all)

    def __contains__(self, key: str) -> bool:
        return key in self._all

    def get(self, key: str) -> Category | None:
        return self._all.get(key)

    def roots(self) -> list[Category]:
        return [c for c in self._all.values() if not c.parents]

    def children(self, key: str) -> list[Category]:
        return [self._all[k] for k in self._children.get(key, ())]

    def ancestors(self, key: str) -> frozenset[str]:
        """Every category above, by every parent."""
        found = self._above.get(key)
        if found is None:
            found = set()
            for parent in self._all[key].parents if key in self._all else ():
                found |= {parent} | self.ancestors(parent)
            found = self._above[key] = frozenset(found)
        return found

    def below(self, key: str) -> frozenset[str]:
        """The category and every one under it."""
        found = self._below.get(key)
        if found is None:
            found = {key}
            for child in self._children.get(key, ()):
                found |= self.below(child)
            found = self._below[key] = frozenset(found)
        return found

    def lineage(self, key: str) -> list[Category]:
        """From its root down to it, by the first parents."""
        found = []
        category = self._all.get(key)
        while category is not None:
            found.append(category)
            category = self._all.get(category.parents[0]) if category.parents else None
        return found[::-1]

    def finest(self, keys: Iterable[str]) -> list[str]:
        """Those with none of the others under them, in their order."""
        keys = list(dict.fromkeys(keys))
        above = set().union(*(self.ancestors(k) for k in keys)) if keys else set()
        return [k for k in keys if k not in above]


@cache
def _loaded(path: Path) -> Categories:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Categories(Category(c["key"], c["name"], tuple(c["parents"]), tuple(c["classes"]),
                               c.get("proposed", True)) for c in data["categories"])
