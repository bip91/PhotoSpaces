"""Criteria as expressions (docs/05, A14): a tree whose leaves are
conditions (an attribute, a value: « Année : 2024 ») and whose nodes are
All (AND), Any (OR) and Not (« Sauf … »); parentheses are nesting.

The search bar is the canonical form of an expression (``Query``): its
tags are combined with AND between attributes and OR within one
(« photos » + « vidéos » shows both); an exclusion (typed with a leading
« - ») removes whatever it matches, whatever the rest.
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Protocol

from .elements import Element, Kind
from .folding import fold
from .paths import is_within


MONTHS_FR = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)
KIND_LABELS_FR = {Kind.PHOTO: "Photos", Kind.VIDEO: "Vidéos", Kind.OTHER: "Autres fichiers"}


_fold = fold  # Kept for the modules that use it.


class Resolver(Protocol):
    """What the library tells a condition whose photos it holds (``bound``):
    core/views.LibraryResolver."""

    def collection(self, collection_id: str) -> frozenset[Path]: ...
    def rated(self, at_least: int) -> frozenset[Path]: ...


SAVED: dict[str, type] = {}  # Key in a saved rule -> its kind of expression.


class Expression:
    """What every node of an expression can be asked, so nobody tests its
    type: its test, compiled once to run on many elements; whether its
    photos come from the library (``needs_library``: a collection, a
    rating, filled in by ``bound``), follow the collections or the marks;
    how it is saved; its label."""

    __slots__ = ()
    # The attribute a condition is on: the bar's tags on the same one are
    # combined with OR. None for a combination (All, Any, Not).
    attribute: str | None = None
    needs_library = False  # Its photos come from the library: bind before matching.
    follows_collections = False  # Its photos or its name come from a collection.
    follows_marks = False  # Its photos change with the marks (a rating).

    def test(self) -> Callable[[Element], bool]:
        """The expression made into one test, to run on many elements."""
        raise NotImplementedError

    def matches(self, element: Element) -> bool:
        return self.test()(element)

    def bound(self, resolver: Resolver) -> Expression:
        """Ready to match: the photos it has from the library filled in."""
        return self

    def followed(self, collections) -> Expression | None:
        """After a change of the collections (``collections.get(id)``): renamed,
        or None if what it stands on is gone."""
        return self

    def negated(self) -> Expression | None:
        """« -… » typed: everything but this (None: the bar has no « sauf sauf »)."""
        return Not(self)

    @property
    def tag_style(self) -> str:
        """How its tag is drawn (a key of the interface's colours)."""
        return self.attribute or "group"

    # Saved in a rule (the universe): each kind says its key and how it is
    # written and read back; a new kind registers itself (SAVED).
    saved_as = ""

    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        if cls.saved_as:  # (A dataclass with slots is made again: the last one stays.)
            SAVED[cls.saved_as] = cls

    def saved(self) -> dict:
        raise NotImplementedError

    @classmethod
    def restored(cls, data: dict) -> Expression:
        raise NotImplementedError


class Condition(Expression):
    """A leaf: an attribute and a value; its own ``matches`` is its test."""

    __slots__ = ()

    def test(self) -> Callable[[Element], bool]:
        return self.matches

    def matches(self, element: Element) -> bool:
        raise NotImplementedError


class _Combination(Expression):
    """All and Any: what they are asked comes from their parts."""

    __slots__ = ()
    parts: tuple[Expression, ...]
    joiner = ""

    @property
    def needs_library(self) -> bool:
        return any(p.needs_library for p in self.parts)

    @property
    def follows_collections(self) -> bool:
        return any(p.follows_collections for p in self.parts)

    @property
    def follows_marks(self) -> bool:
        return any(p.follows_marks for p in self.parts)

    def bound(self, resolver: Resolver) -> Expression:
        if not self.needs_library:
            return self
        return type(self)(tuple(p.bound(resolver) for p in self.parts))

    def followed(self, collections) -> Expression | None:
        if not self.follows_collections:
            return self
        parts = tuple(p for p in (p.followed(collections) for p in self.parts) if p is not None)
        return type(self)(parts) if parts else None

    def saved(self) -> dict:
        return {self.saved_as: [p.saved() for p in self.parts]}

    @classmethod
    def restored(cls, data: dict) -> Expression:
        return cls(tuple(criterion_from_dict(d) for d in data[cls.saved_as]))

    @property
    def label(self) -> str:
        return "(" + f" {self.joiner} ".join(p.label for p in self.parts) + ")"


@dataclass(frozen=True, slots=True)
class All(_Combination):
    """AND (« + »): every part matches. With no part, everything does."""

    parts: tuple[Expression, ...] = ()
    saved_as = "all"
    joiner = "et"

    def test(self) -> Callable[[Element], bool]:
        tests = tuple(p.test() for p in self.parts)
        if not tests:
            return lambda element: True
        if len(tests) == 1:
            return tests[0]  # One part (a rule, often): its own test, no wrapper.

        def every(element: Element) -> bool:
            for test in tests:
                if not test(element):
                    return False
            return True
        return every


@dataclass(frozen=True, slots=True)
class Any(_Combination):
    """OR: one part is enough. With no part, nothing matches."""

    parts: tuple[Expression, ...] = ()
    saved_as = "any"
    joiner = "ou"

    def test(self) -> Callable[[Element], bool]:
        tests = tuple(p.test() for p in self.parts)
        if not tests:
            return lambda element: False
        if len(tests) == 1:
            return tests[0]

        def one(element: Element) -> bool:
            for test in tests:
                if test(element):
                    return True
            return False
        return one

@dataclass(frozen=True, slots=True)
class NameCriterion(Condition):
    text: str
    folded: str = field(init=False, repr=False, compare=False)
    attribute = "name"
    saved_as = "name"

    def saved(self) -> dict:
        return {"name": self.text}

    @classmethod
    def restored(cls, data: dict) -> NameCriterion:
        return cls(data["name"])

    def __post_init__(self) -> None:
        object.__setattr__(self, "folded", fold(self.text))

    def matches(self, element: Element) -> bool:
        return self.folded in element.folded_name

    @property
    def label(self) -> str:
        return f"Nom : {self.text}"


@dataclass(frozen=True, slots=True)
class DateCriterion(Condition):
    start: date
    end: date  # Inclusive.
    text: str
    unit: str = "Date"  # « Année », « Mois », « Jour »: the name of the filter chosen.
    attribute = "date"
    saved_as = "date"

    def saved(self) -> dict:
        return {"date": [self.start.isoformat(), self.end.isoformat()], "text": self.text,
                "unit": self.unit}

    @classmethod
    def restored(cls, data: dict) -> DateCriterion:
        start, end = (date.fromisoformat(d) for d in data["date"])
        return cls(start, end, data["text"], data.get("unit", "Date"))

    def matches(self, element: Element) -> bool:
        return self.start.toordinal() <= element.day <= self.end.toordinal()

    @property
    def label(self) -> str:
        return f"{self.unit} : {self.text}"

    @classmethod
    def year(cls, year: int) -> DateCriterion:
        return cls(date(year, 1, 1), date(year, 12, 31), str(year), "Année")

    @classmethod
    def month(cls, year: int, month: int) -> DateCriterion:
        last = calendar.monthrange(year, month)[1]
        return cls(date(year, month, 1), date(year, month, last), f"{MONTHS_FR[month - 1]} {year}",
                   "Mois")

    @classmethod
    def day(cls, day: date) -> DateCriterion:
        return cls(day, day, f"{day.day} {MONTHS_FR[day.month - 1]} {day.year}", "Jour")


@dataclass(frozen=True, slots=True)
class FolderCriterion(Condition):
    folder: Path
    attribute = "folder"
    saved_as = "folder"

    def saved(self) -> dict:
        return {"folder": str(self.folder)}

    @classmethod
    def restored(cls, data: dict) -> FolderCriterion:
        return cls(Path(data["folder"]))

    def matches(self, element: Element) -> bool:
        return is_within(element.path, self.folder)

    @property
    def label(self) -> str:
        return f"Dossier : {self.folder.name}"


@dataclass(frozen=True)
class CollectionCriterion(Condition):
    """In an album, or found by a rule. Its photos change with the
    collection, so it is ``bound`` to the library before use."""

    collection_id: str
    name: str = field(default="", compare=False)
    is_album: bool = field(default=True, compare=False)
    members: frozenset[Path] = field(default=frozenset(), compare=False, repr=False)
    attribute = "collection"
    needs_library = True
    follows_collections = True
    saved_as = "collection"

    def saved(self) -> dict:
        return {"collection": self.collection_id, "text": self.name, "album": self.is_album}

    @classmethod
    def restored(cls, data: dict) -> CollectionCriterion:
        return cls(data["collection"], data.get("text", ""), data.get("album", True))

    def matches(self, element: Element) -> bool:
        return element.path in self.members

    def bound(self, resolver: Resolver) -> CollectionCriterion:
        return replace(self, members=resolver.collection(self.collection_id))

    def followed(self, collections) -> CollectionCriterion | None:
        collection = collections.get(self.collection_id)
        if collection is None:
            return None
        return CollectionCriterion(collection.id, collection.name, collection.is_album)

    @property
    def label(self) -> str:
        return f"{'Album' if self.is_album else 'Règle'} : {self.name}"


@dataclass(frozen=True, slots=True)
class KindCriterion(Condition):
    kind: Kind
    attribute = "kind"
    saved_as = "kind"

    def saved(self) -> dict:
        return {"kind": self.kind.value}

    @classmethod
    def restored(cls, data: dict) -> KindCriterion:
        return cls(Kind(data["kind"]))

    def matches(self, element: Element) -> bool:
        return element.kind is self.kind

    @property
    def label(self) -> str:
        return f"Type : {KIND_LABELS_FR[self.kind]}"


@dataclass(frozen=True)
class RatingCriterion(Condition):
    """At least ``at_least`` stars (1 to 3). Ratings live in the universe,
    not in the element: its photos are filled in by ``bind``."""

    at_least: int
    members: frozenset[Path] = field(default=frozenset(), compare=False, repr=False)
    attribute = "rating"
    needs_library = True
    follows_marks = True
    saved_as = "rating"

    def saved(self) -> dict:
        return {"rating": self.at_least}

    @classmethod
    def restored(cls, data: dict) -> RatingCriterion:
        return cls(int(data["rating"]))

    def matches(self, element: Element) -> bool:
        return element.path in self.members

    def bound(self, resolver: Resolver) -> RatingCriterion:
        return replace(self, members=resolver.rated(self.at_least))

    @property
    def label(self) -> str:
        stars = "★" * self.at_least
        return f"Note : {stars}" if self.at_least >= 3 else f"Note : au moins {stars}"


@dataclass(frozen=True, slots=True)
class Not(Expression):
    """« Sauf … »: leaves out what its part matches."""

    part: Expression
    saved_as = "not"

    def test(self) -> Callable[[Element], bool]:
        test = self.part.test()
        return lambda element: not test(element)

    @property
    def tag_style(self) -> str:
        return "exclude"

    def negated(self) -> Expression | None:
        return None

    def saved(self) -> dict:
        return {"not": self.part.saved()}

    @classmethod
    def restored(cls, data: dict) -> Not:
        return cls(criterion_from_dict(data["not"]))

    @property
    def needs_library(self) -> bool:
        return self.part.needs_library

    @property
    def follows_collections(self) -> bool:
        return self.part.follows_collections

    @property
    def follows_marks(self) -> bool:
        return self.part.follows_marks

    def bound(self, resolver: Resolver) -> Not:
        return Not(self.part.bound(resolver)) if self.needs_library else self

    def followed(self, collections) -> Not | None:
        part = self.part.followed(collections)
        return Not(part) if part is not None else None

    @property
    def label(self) -> str:
        label = self.part.label
        return f"Sauf {label[0].lower()}{label[1:]}"


@dataclass(frozen=True, slots=True)
class ExtensionCriterion(Condition):
    """A file type by its extension (« .heic »). Same attribute as « Photos »,
    « Vidéos »: one or the other is enough."""

    extension: str  # Lower case, with its dot.
    attribute = "kind"
    saved_as = "extension"

    def saved(self) -> dict:
        return {"extension": self.extension}

    @classmethod
    def restored(cls, data: dict) -> ExtensionCriterion:
        return cls(data["extension"])

    def matches(self, element: Element) -> bool:
        return element.extension == self.extension

    @property
    def label(self) -> str:
        return f"Type : {self.extension}"


def extension_of(element: Element) -> str:
    """The extension the user sees (the name, not the trash's stored path)."""
    return element.extension


Criterion = Expression  # A tag of the bar: a condition, or an exclusion of one.


@dataclass(frozen=True, slots=True)
class Query:
    """The search bar: its tags in order, the canonical form of an
    expression (``expression``): AND between attributes, OR within one,
    each exclusion apart."""

    criteria: tuple[Expression, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.criteria)

    def add(self, criterion: Expression) -> Query:
        if criterion in self.criteria:
            return self
        return Query(self.criteria + (criterion,))

    def remove(self, criterion: Expression) -> Query:
        """The cross on a tag: removes the criterion, destroys nothing."""
        return Query(tuple(c for c in self.criteria if c != criterion))

    @property
    def expression(self) -> Expression:
        """The tree the tags stand for, grouped once (not for each element)."""
        groups: list[list[Expression]] = []
        by_attribute: dict[str, list[Expression]] = {}
        for criterion in self.criteria:
            if criterion.attribute is None:  # An exclusion: a part of its own.
                groups.append([criterion])
            elif criterion.attribute in by_attribute:
                by_attribute[criterion.attribute].append(criterion)
            else:
                by_attribute[criterion.attribute] = [criterion]
                groups.append(by_attribute[criterion.attribute])
        parts = tuple(g[0] if len(g) == 1 else Any(tuple(g)) for g in groups)
        return parts[0] if len(parts) == 1 else All(parts)

    @property
    def follows_collections(self) -> bool:
        """Some tag changes with a collection (its photos, its name)."""
        return any(c.follows_collections for c in self.criteria)

    @property
    def follows_marks(self) -> bool:
        """Some tag changes with the marks: a rating changed, search again."""
        return any(c.follows_marks for c in self.criteria)

    def followed(self, collections) -> Query:
        """After a change of the collections: their tags renamed, those of
        deleted collections gone (``collections.get(id)``)."""
        if not self.follows_collections:
            return self
        return Query(tuple(c for c in (c.followed(collections) for c in self.criteria)
                           if c is not None))


_KIND_WORDS = {
    "photo": Kind.PHOTO, "photos": Kind.PHOTO, "image": Kind.PHOTO, "images": Kind.PHOTO,
    "video": Kind.VIDEO, "videos": Kind.VIDEO,
    "autre": Kind.OTHER, "autres": Kind.OTHER, "document": Kind.OTHER, "documents": Kind.OTHER,
}
_MONTH_WORDS = {_fold(name): index + 1 for index, name in enumerate(MONTHS_FR)}


def parse_term(text: str) -> Criterion | None:
    """Turn what the user typed into a suggested tag."""
    term = text.strip()
    if not term:
        return None
    if term.startswith("-"):  # « -lzn »: everything but that.
        inner = parse_term(term[1:])
        return inner.negated() if inner is not None else None
    folded = _fold(term)
    if folded in _KIND_WORDS:
        return KindCriterion(_KIND_WORDS[folded])
    if re.fullmatch(r"\.[a-z0-9]{1,6}", folded):  # « .heic »
        return ExtensionCriterion(folded)
    try:
        if m := re.fullmatch(r"(\d{4})", term):
            return DateCriterion.year(int(m[1]))
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})", term):
            return DateCriterion.month(int(m[1]), int(m[2]))
        if m := re.fullmatch(r"(\d{1,2})/(\d{4})", term):
            return DateCriterion.month(int(m[2]), int(m[1]))
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", term):
            return DateCriterion.day(date(int(m[1]), int(m[2]), int(m[3])))
        if m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", term):
            return DateCriterion.day(date(int(m[3]), int(m[2]), int(m[1])))
        if (m := re.fullmatch(r"(\w+)\s+(\d{4})", folded)) and m[1] in _MONTH_WORDS:
            return DateCriterion.month(int(m[2]), _MONTH_WORDS[m[1]])
    except ValueError:
        pass  # Not a valid date: treat it as a name.
    return NameCriterion(term)


# -- saving a query (rules) ----------------------------------------------------


def criterion_to_dict(criterion: Criterion) -> dict:
    return criterion.saved()


def criterion_from_dict(data: dict) -> Criterion:
    """The criterion a saved rule holds: by its key (``saved_as``)."""
    kind = next((SAVED[key] for key in data if key in SAVED), None)
    if kind is None:
        raise ValueError(f"unknown criterion {data!r}")
    return kind.restored(data)


def query_to_list(query: Query) -> list[dict]:
    return [criterion_to_dict(c) for c in query.criteria]


def query_from_list(items: list[dict]) -> Query:
    return Query(tuple(criterion_from_dict(item) for item in items))
