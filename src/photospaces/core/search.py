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
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Protocol

from .elements import Element, Kind
from .folding import fold
from .paths import is_within


DAYS_FR = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MONTHS_FR = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)
KIND_LABELS_FR = {Kind.PHOTO: "Photos", Kind.VIDEO: "Vidéos", Kind.OTHER: "Autres fichiers"}


_fold = fold  # Kept for the modules that use it.


class Resolver(Protocol):
    """What the library tells a condition whose values it holds or works
    out (core/views.LibraryResolver): the elements it matches."""

    def members(self, condition: Condition) -> frozenset[Path]: ...


SAVED: dict[str, type] = {}  # Key in a saved rule -> its kind of expression.


class Expression:
    """What every node of an expression can be asked, so nobody tests its
    type: its test, compiled once to run on many elements; whether some
    values come from the library (``needs_library``: a fact, a computation,
    filled in by ``bound``), follow the collections or the marks; the
    attributes it uses; how it is saved; its label."""

    __slots__ = ()
    # The attribute a condition is on (« Datable.taken_at »): the bar's tags
    # on the same one are combined with OR. None for a combination.
    attribute: str | None = None
    follows_collections = False  # Its photos or its name come from a collection.
    follows_marks = False  # Its photos change with the marks (a rating).

    @property
    def needs_library(self) -> bool:
        """Some values come from the library: ``bound`` before ``test``."""
        return False

    def attributes(self) -> frozenset[str]:
        """The attributes it uses (an analysis to start, a frontier to check)."""
        return frozenset()

    def test(self) -> Callable[[Element], bool]:
        """The expression made into one test, to run on many elements."""
        raise NotImplementedError

    def matches(self, element: Element) -> bool:
        return self.test()(element)

    def bound(self, resolver: Resolver) -> Expression:
        """Ready to test: the elements matched by what the library holds filled in."""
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
        return "group"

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
    """A leaf: an attribute (its ``attribute`` field, « Datable.taken_at »
    by default for a date) and the values it ``accepts``. How the elements
    with those values are found depends on where the attribute's values
    come from (core/origins.py): read from each element (a projection), or
    the set the library gives (a fact, a computation), filled in by
    ``bound``. ``data``: the attribute's data type, which draws its tag."""

    __slots__ = ()
    data = ""

    def accepts(self, value) -> bool:
        """Whether a value of its attribute is one it stands for."""
        return self.accepting()(value)

    def accepting(self) -> Callable[[object], bool]:
        """``accepts`` made once, to run on many values."""
        raise NotImplementedError

    @property
    def origin(self):
        from .origins import origin_of
        return origin_of(self.attribute)

    @property
    def needs_library(self) -> bool:
        return self.origin.kind != "projection"

    def attributes(self) -> frozenset[str]:
        return frozenset({self.attribute})

    def test(self) -> Callable[[Element], bool]:
        origin = self.origin
        if origin.kind != "projection":
            raise ValueError(f"« {self.label} »: its values are in the library, bind it first")
        read, accepts = origin.read, self.accepting()
        return lambda element: accepts(read(element))

    def bound(self, resolver: Resolver) -> Expression:
        return Bound(self, resolver.members(self)) if self.needs_library else self

    @property
    def tag_style(self) -> str:
        return self.data

    # Saved: its attribute only when it is not the usual one (rules saved
    # before attributes existed read back unchanged).
    def _with_attribute(self, data: dict) -> dict:
        usual = type(self).__dataclass_fields__["attribute"].default
        if self.attribute != usual:
            data["on"] = self.attribute
            if getattr(self, "title", ""):
                data["title"] = self.title
        return data


def _on(data: dict) -> dict:
    """The attribute of a saved condition, if not the usual one."""
    found = {"attribute": data["on"]} if "on" in data else {}
    if "title" in data:
        found["title"] = data["title"]
    return found


@dataclass(frozen=True, slots=True)
class Bound(Expression):
    """A condition with the elements it matches, from the library: what is
    tested, never saved nor shown."""

    condition: Condition
    members: frozenset[Path] = field(default=frozenset(), compare=False, repr=False)

    def test(self) -> Callable[[Element], bool]:
        members = self.members
        return lambda element: element.path in members

    def attributes(self) -> frozenset[str]:
        return self.condition.attributes()

    @property
    def label(self) -> str:
        return self.condition.label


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

    def attributes(self) -> frozenset[str]:
        return frozenset().union(*(p.attributes() for p in self.parts))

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
        said = [p.label.split(" : ", 1) for p in self.parts]
        if len({s[0] for s in said}) == 1 and all(len(s) == 2 for s in said):  # « Personne : Paul et Marion ».
            return f"{said[0][0]} : " + f" {self.joiner} ".join(s[1] for s in said)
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
    """Text that contains these letters (accents and case aside): a file's
    name by default, any text attribute otherwise (``title`` names it)."""

    text: str
    attribute: str = "Stored.filename"
    title: str = field(default="", compare=False)
    folded: str = field(init=False, repr=False, compare=False)
    data = "text"
    saved_as = "name"

    def __post_init__(self) -> None:
        object.__setattr__(self, "folded", fold(self.text))

    def saved(self) -> dict:
        return self._with_attribute({"name": self.text})

    @classmethod
    def restored(cls, data: dict) -> NameCriterion:
        return cls(data["name"], **_on(data))

    @property
    def follows_marks(self) -> bool:
        return self.attribute != "Stored.filename"  # What the person wrote (a comment).

    def accepting(self) -> Callable[[object], bool]:
        folded = self.folded
        return lambda value: value is not None and folded in value

    @property
    def label(self) -> str:
        return f"{self.title or 'Nom'} : {self.text}"


@dataclass(frozen=True, slots=True)
class DateCriterion(Condition):
    start: date
    end: date  # Inclusive.
    text: str
    unit: str = "Date"  # « Année », « Mois », « Jour »: the name of the filter chosen.
    attribute: str = "Datable.taken_at"
    data = "date"
    saved_as = "date"

    def saved(self) -> dict:
        return self._with_attribute({"date": [self.start.isoformat(), self.end.isoformat()],
                                     "text": self.text, "unit": self.unit})

    @classmethod
    def restored(cls, data: dict) -> DateCriterion:
        start, end = (date.fromisoformat(d) for d in data["date"])
        on = _on(data)
        on.pop("title", None)
        return cls(start, end, data["text"], data.get("unit", "Date"), **on)

    def accepting(self) -> Callable[[object], bool]:
        """A value is a day (its ordinal)."""
        first, last = self.start.toordinal(), self.end.toordinal()
        return lambda day: day is not None and first <= day <= last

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
    attribute: str = "Stored.folder"
    data = "path"
    saved_as = "folder"

    def saved(self) -> dict:
        return {"folder": str(self.folder)}

    @classmethod
    def restored(cls, data: dict) -> FolderCriterion:
        return cls(Path(data["folder"]))

    def accepting(self) -> Callable[[object], bool]:
        """A value is a file's path."""
        folder = self.folder
        return lambda path: is_within(path, folder)

    @property
    def label(self) -> str:
        return f"Dossier : {self.folder.name}"


@dataclass(frozen=True, slots=True)
class CollectionCriterion(Condition):
    """In an album, or found by a rule: links of the universe, the
    collection's elements when it is bound."""

    collection_id: str
    name: str = field(default="", compare=False)
    is_album: bool = field(default=True, compare=False)
    attribute: str = "Member.collections"
    data = "collection"
    follows_collections = True
    saved_as = "collection"

    def saved(self) -> dict:
        return {"collection": self.collection_id, "text": self.name, "album": self.is_album}

    @classmethod
    def restored(cls, data: dict) -> CollectionCriterion:
        return cls(data["collection"], data.get("text", ""), data.get("album", True))

    def accepting(self) -> Callable[[object], bool]:
        """A value is the identities of the collections an element is in."""
        collection_id = self.collection_id
        return lambda ids: ids is not None and collection_id in ids

    def followed(self, collections) -> CollectionCriterion | None:
        collection = collections.get(self.collection_id)
        if collection is None:
            return None
        return CollectionCriterion(collection.id, collection.name, collection.is_album)

    @property
    def label(self) -> str:
        return f"{'Album' if self.is_album else 'Règle'} : {self.name}"


@dataclass(frozen=True)
class PersonCriterion(Condition):
    """A person is on it: links of the universe (core/people.py), or evidently
    (core/evident); the person's photos when it is bound."""

    person_id: str
    name: str = field(default="", compare=False)
    attribute: str = "Depicts.people"
    data = "person"
    saved_as = "person"

    def saved(self) -> dict:
        return {"person": self.person_id, "text": self.name}

    @classmethod
    def restored(cls, data: dict) -> PersonCriterion:
        return cls(data["person"], data.get("text", ""))

    def accepting(self) -> Callable[[object], bool]:
        """A value is the identities of the people on an element."""
        person_id = self.person_id
        return lambda ids: ids is not None and person_id in ids

    @property
    def label(self) -> str:
        return f"Personne : {self.name}"


@dataclass(frozen=True)
class ThingCriterion(Condition):
    """A thing is on it, as the person confirmed (core/things.py): its
    photos when it is bound."""

    thing_id: str
    name: str = field(default="", compare=False)
    attribute: str = "Shows.things"
    data = "thing"
    saved_as = "thing"

    def saved(self) -> dict:
        return {"thing": self.thing_id, "text": self.name}

    @classmethod
    def restored(cls, data: dict) -> ThingCriterion:
        return cls(data["thing"], data.get("text", ""))

    def accepting(self) -> Callable[[object], bool]:
        thing_id = self.thing_id
        return lambda ids: ids is not None and thing_id in ids

    @property
    def label(self) -> str:
        return f"Objet : {self.name}"


@dataclass(frozen=True, slots=True)
class TagCriterion(Condition):
    """A subject of a kind of tag (core/tags.TagKind), or one under it: its
    photos when it is bound (« Lieu : Bretagne » finds Cancale's). The
    common criterion of the kinds of tag (places first; people and things
    have theirs, older)."""

    subject_id: str
    name: str = field(default="", compare=False)
    attribute: str = "Located.places"
    title: str = field(default="Lieu", compare=False)
    kind: str = "places"  # The kind of tag (Library.tags).
    data = "tag"
    saved_as = "tag"

    def saved(self) -> dict:
        return self._with_attribute({"tag": self.subject_id, "text": self.name, "kind": self.kind})

    @classmethod
    def restored(cls, data: dict) -> TagCriterion:
        return cls(data["tag"], data.get("text", ""), kind=data.get("kind", "places"), **_on(data))

    def accepting(self) -> Callable[[object], bool]:
        subject_id = self.subject_id
        return lambda ids: ids is not None and subject_id in ids

    @property
    def label(self) -> str:
        return f"{self.title} : {self.name}"


@dataclass(frozen=True, slots=True)
class KindCriterion(Condition):
    kind: Kind
    attribute: str = "Stored.type"
    data = "filetype"
    saved_as = "kind"

    def saved(self) -> dict:
        return {"kind": self.kind.value}

    @classmethod
    def restored(cls, data: dict) -> KindCriterion:
        return cls(Kind(data["kind"]))

    def accepting(self) -> Callable[[object], bool]:
        """A value is (kind, extension)."""
        kind = self.kind
        return lambda value: value[0] is kind

    @property
    def label(self) -> str:
        return f"Type : {KIND_LABELS_FR[self.kind]}"


@dataclass(frozen=True, slots=True)
class RatingCriterion(Condition):
    """At least ``at_least`` stars (1 to 3): a fact of the universe."""

    at_least: int
    attribute: str = "Rateable.rating"
    data = "stars"
    follows_marks = True
    saved_as = "rating"

    def saved(self) -> dict:
        return {"rating": self.at_least}

    @classmethod
    def restored(cls, data: dict) -> RatingCriterion:
        return cls(int(data["rating"]))

    def accepting(self) -> Callable[[object], bool]:
        at_least = self.at_least
        return lambda stars: (stars or 0) >= at_least

    @property
    def label(self) -> str:
        stars = "★" * self.at_least
        return f"Note : {stars}" if self.at_least >= 3 else f"Note : au moins {stars}"


@dataclass(frozen=True, slots=True)
class LabelCriterion(Condition):
    """One of the labels an element carries (an analysis: « voiture »):
    ``attribute`` is required, ``title`` names it (« Contient »)."""

    value: str
    attribute: str = ""
    title: str = field(default="", compare=False)
    data = "labels"
    saved_as = "label"

    def saved(self) -> dict:
        return self._with_attribute({"label": self.value})

    @classmethod
    def restored(cls, data: dict) -> LabelCriterion:
        return cls(data["label"], **_on(data))

    def accepting(self) -> Callable[[object], bool]:
        wanted = fold(self.value)
        return lambda labels: labels is not None and any(fold(label) == wanted for label in labels)

    @property
    def label(self) -> str:
        return f"{self.title or 'Étiquette'} : {self.value}"


@dataclass(frozen=True, slots=True)
class ChoiceCriterion(Condition):
    """One value among a few, exactly (« Appareil : NIKON Z 5 »):
    ``attribute`` is required, ``title`` names it."""

    value: str
    attribute: str = ""
    title: str = field(default="", compare=False)
    data = "choice"
    saved_as = "choice"

    def saved(self) -> dict:
        return self._with_attribute({"choice": self.value})

    @classmethod
    def restored(cls, data: dict) -> ChoiceCriterion:
        return cls(data["choice"], **_on(data))

    def accepting(self) -> Callable[[object], bool]:
        wanted = self.value
        return lambda value: value == wanted

    @property
    def label(self) -> str:
        return f"{self.title or 'Valeur'} : {self.value}"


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

    def attributes(self) -> frozenset[str]:
        return self.part.attributes()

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
    attribute: str = "Stored.type"
    data = "filetype"
    saved_as = "extension"

    def saved(self) -> dict:
        return {"extension": self.extension}

    @classmethod
    def restored(cls, data: dict) -> ExtensionCriterion:
        return cls(data["extension"])

    def accepting(self) -> Callable[[object], bool]:
        """A value is (kind, extension)."""
        extension = self.extension
        return lambda value: value[1] == extension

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
