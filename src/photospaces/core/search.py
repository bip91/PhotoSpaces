"""Tag search: each criterion is a removable tag, and the tags form a real
structured query (not free text).

Criteria of different families are combined with AND; criteria of the same
family with OR (« photos » + « vidéos » shows both). An excluding criterion
(typed with a leading « - ») removes whatever it matches, whatever the rest.
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from .elements import Element, Kind
from .folding import fold
from .paths import is_within


class Family(StrEnum):
    NAME = "name"
    DATE = "date"
    FOLDER = "folder"
    KIND = "kind"
    COLLECTION = "collection"
    RATING = "rating"
    EXCLUDE = "exclude"


MONTHS_FR = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)
KIND_LABELS_FR = {Kind.PHOTO: "Photos", Kind.VIDEO: "Vidéos", Kind.OTHER: "Autres fichiers"}


_fold = fold  # Kept for the modules that use it.


class Resolver(Protocol):
    """What the library tells a criterion whose photos it holds (``bind``):
    core/views.LibraryResolver."""

    def collection(self, collection_id: str) -> frozenset[Path]: ...
    def rated(self, at_least: int) -> frozenset[Path]: ...


SAVED: dict[str, type] = {}  # Key in a saved rule -> its kind of criterion.


class BaseCriterion:
    """What every criterion can be asked, so nobody tests its type: most
    match an element by its own fields; some have their photos from the
    library (``needs_library``: a collection, a rating), filled in by
    ``bound``; those that follow a collection change with it."""

    __slots__ = ()
    needs_library = False  # Its photos come from the library: bind before matching.
    follows_collections = False  # Its photos or its name come from a collection.
    follows_marks = False  # Its photos change with the marks (a rating).

    def bound(self, resolver: Resolver):
        """Ready to match: its photos filled in."""
        return self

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
    def restored(cls, data: dict) -> BaseCriterion:
        raise NotImplementedError

    def followed(self, collections):
        """After a change of the collections (``collections.get(id)``): renamed,
        or None if its collection is gone."""
        return self


@dataclass(frozen=True, slots=True)
class NameCriterion(BaseCriterion):
    text: str
    folded: str = field(init=False, repr=False, compare=False)
    family = Family.NAME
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
class DateCriterion(BaseCriterion):
    start: date
    end: date  # Inclusive.
    text: str
    unit: str = "Date"  # « Année », « Mois », « Jour »: the name of the filter chosen.
    family = Family.DATE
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
class FolderCriterion(BaseCriterion):
    folder: Path
    family = Family.FOLDER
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
class CollectionCriterion(BaseCriterion):
    """In an album, or found by a rule. Its photos change with the
    collection, so a query is ``bind``-ed to the library before use."""

    collection_id: str
    name: str = field(default="", compare=False)
    is_album: bool = field(default=True, compare=False)
    members: frozenset[Path] = field(default=frozenset(), compare=False, repr=False)
    family = Family.COLLECTION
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
class KindCriterion(BaseCriterion):
    kind: Kind
    family = Family.KIND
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
class RatingCriterion(BaseCriterion):
    """At least ``at_least`` stars (1 to 3). Ratings live in the universe,
    not in the element: its photos are filled in by ``bind``."""

    at_least: int
    members: frozenset[Path] = field(default=frozenset(), compare=False, repr=False)
    family = Family.RATING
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
class NotCriterion(BaseCriterion):
    """« Sauf … »: leaves out what the inner criterion matches."""

    inner: NameCriterion | DateCriterion | FolderCriterion | KindCriterion | ExtensionCriterion \
        | CollectionCriterion | RatingCriterion
    family = Family.EXCLUDE
    saved_as = "not"

    def saved(self) -> dict:
        return {"not": self.inner.saved()}

    @classmethod
    def restored(cls, data: dict) -> NotCriterion:
        return cls(criterion_from_dict(data["not"]))

    def matches(self, element: Element) -> bool:
        """True when the element is left out."""
        return self.inner.matches(element)

    @property
    def needs_library(self) -> bool:
        return self.inner.needs_library

    @property
    def follows_collections(self) -> bool:
        return self.inner.follows_collections

    @property
    def follows_marks(self) -> bool:
        return self.inner.follows_marks

    def bound(self, resolver: Resolver) -> NotCriterion:
        return NotCriterion(self.inner.bound(resolver))

    def followed(self, collections) -> NotCriterion | None:
        inner = self.inner.followed(collections)
        return NotCriterion(inner) if inner is not None else None

    @property
    def label(self) -> str:
        label = self.inner.label
        return f"Sauf {label[0].lower()}{label[1:]}"


@dataclass(frozen=True, slots=True)
class ExtensionCriterion(BaseCriterion):
    """A file type by its extension (« .heic »). Same family as « Photos »,
    « Vidéos »: one or the other is enough."""

    extension: str  # Lower case, with its dot.
    family = Family.KIND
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


Criterion = (NameCriterion | DateCriterion | FolderCriterion | KindCriterion
             | ExtensionCriterion | NotCriterion)


@dataclass(frozen=True, slots=True)
class Query:
    criteria: tuple[Criterion, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.criteria)

    def add(self, criterion: Criterion) -> Query:
        if criterion in self.criteria:
            return self
        return Query(self.criteria + (criterion,))

    def remove(self, criterion: Criterion) -> Query:
        """The cross on a tag: removes the criterion, destroys nothing."""
        return Query(tuple(c for c in self.criteria if c != criterion))

    @property
    def follows_collections(self) -> bool:
        """Some criterion changes with a collection (its photos, its name)."""
        return any(c.follows_collections for c in self.criteria)

    @property
    def follows_marks(self) -> bool:
        """Some criterion changes with the marks: a rating changed, search again."""
        return any(c.follows_marks for c in self.criteria)

    @property
    def needs_library(self) -> bool:
        """Some criterion has its photos from the library: ``bind`` it."""
        return any(c.needs_library for c in self.criteria)

    def bind(self, resolver: Resolver) -> Query:
        """Fill in the photos of the criteria that have them from the
        library (a collection, a rating)."""
        if not self.needs_library:
            return self
        return Query(tuple(c.bound(resolver) for c in self.criteria))

    def followed(self, collections) -> Query:
        """After a change of the collections: their tags renamed, those of
        deleted collections gone (``collections.get(id)``)."""
        if not self.follows_collections:
            return self
        return Query(tuple(c for c in (c.followed(collections) for c in self.criteria)
                           if c is not None))

    def matches(self, element: Element) -> bool:
        return self.predicate()(element)

    def predicate(self) -> Callable[[Element], bool]:
        """The query made into one test, to run on many elements: the
        criteria are grouped by family once, not for each element (AND
        between families, OR within one, an exclusion removes)."""
        families: dict[Family, list] = {}
        excluded = []
        for criterion in self.criteria:
            if criterion.family is Family.EXCLUDE:  # « Sauf … »: matches what it leaves out.
                excluded.append(criterion.matches)
            else:
                families.setdefault(criterion.family, []).append(criterion.matches)
        groups = list(families.values())
        if not groups and not excluded:
            return lambda element: True
        if len(groups) == 1 and len(groups[0]) == 1 and not excluded:
            return groups[0][0]  # One criterion (a rule, often): its own test, no wrapper.

        def test(element: Element) -> bool:
            for group in groups:
                for matches in group:
                    if matches(element):
                        break
                else:
                    return False
            for matches in excluded:
                if matches(element):
                    return False
            return True
        return test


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
        if inner is None or isinstance(inner, NotCriterion):
            return None
        return NotCriterion(inner)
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
