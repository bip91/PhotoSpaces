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
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .vocabulary import Entry, Vocabulary

DATA = Path(__file__).parent / "data" / "categories.json"


@dataclass(frozen=True)
class Category(Entry):
    classes: tuple[int, ...] = ()  # The recogniser's classes it gathers itself (not its children's).
    proposed: bool = True  # False: a catch-all (« Objets »), never proposed alone.


class Categories(Vocabulary):
    """The categories of objects (core/vocabulary.Vocabulary)."""

    name = "categories"

    @classmethod
    def load(cls, path: Path = DATA) -> Categories:
        return _loaded(path)


@cache
def _loaded(path: Path) -> Categories:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Categories(Category(c["key"], c["name"], tuple(c["parents"]), tuple(c["classes"]),
                               c.get("proposed", True)) for c in data["categories"])
