"""Attributes and the handling of their data types (docs/05, A14).

An attribute is a field of a trait that declares a data type (``Field.data``
in the schema, core/photolibrary.py): « Datable.taken_at » is a date,
« Rateable.rating » stars. Its data type is handled here, once for every
attribute of that type: what one may type (« juillet 2024 »), its levels
(a date: year, month), its values among some elements with their counts
(the suggestions), how its tag is drawn. A new field with a known data
type is searchable and offered by itself; a new data type is one more
entry in ``DATA_TYPES``.

The values are counted when first asked, reading what each element
already holds (Element's worked-out fields, a projection of its file), or
what the library tells (ratings, collections).
"""

from __future__ import annotations

from itertools import groupby

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from functools import cache
from operator import attrgetter
from pathlib import Path
from typing import TYPE_CHECKING

from .elements import Kind
from .folding import fold
from .search import (
    DAYS_FR, MONTHS_FR, Condition, DateCriterion, ExtensionCriterion, Expression,
    FolderCriterion, KindCriterion, LabelCriterion, NameCriterion, RatingCriterion,
)

if TYPE_CHECKING:
    from photospaces.engine.model import Schema

    from .suggest import Suggester


_KIND_WORDS = {
    "photo": Kind.PHOTO, "photos": Kind.PHOTO, "image": Kind.PHOTO, "images": Kind.PHOTO,
    "video": Kind.VIDEO, "videos": Kind.VIDEO,
    "autre": Kind.OTHER, "autres": Kind.OTHER, "document": Kind.OTHER, "documents": Kind.OTHER,
}
_MONTH_WORDS = {fold(name): index + 1 for index, name in enumerate(MONTHS_FR)}


@dataclass(frozen=True, slots=True)
class Suggestion:
    criterion: Condition | None  # None: a filter to complete (see ``fill``).
    count: int | None  # Elements matched (None: not counted, a rule); for a filter, its number of values.
    detail: str = ""  # Shown after the label, e.g. the parent of a folder.
    fill: str = ""  # A filter: the text to put in the field, « Dossier : ».
    label: str = ""
    group: str = ""  # A heading its value goes under in a menu (« Par extension »).

    @property
    def text(self) -> str:
        return self.label or (self.criterion.label if self.criterion else "")


@dataclass(frozen=True)
class Level:
    """A degree of an attribute: a date has its year, its month, its day;
    most attributes have one level. One may filter on it, and group by it."""

    name: str  # « Année »: the filter's name in the suggestions.
    words: tuple[str, ...]
    key: str = ""  # What the data type knows it by (« year »).
    offered: bool = True  # Offered as a filter (the day: only to group by).


class Group:
    """Elements of a view that share a value of an attribute at one level:
    ``condition`` stands for it (« Jour : 19 décembre 2026 »), ``title``
    heads it (« Samedi 19 décembre 2026 »). Both are made when asked, from
    the value, by ``say`` (value → (condition, title)): a view of 50 000
    photos has 13 000 days, and only a few titles show, a condition only
    when a title is clicked (perf review, 2026-12-19: 156 → 50 ms)."""

    __slots__ = ("value", "elements", "_say", "_said")

    def __init__(self, value, elements: list, say: Callable[[object], tuple[Condition, str]]) -> None:
        self.value, self.elements, self._say, self._said = value, elements, say, None

    def _both(self) -> tuple[Condition, str]:
        if self._said is None:
            self._said = self._say(self.value)
        return self._said

    @property
    def condition(self) -> Condition:
        return self._both()[0]

    @property
    def title(self) -> str:
        return self._both()[1]

    def __repr__(self) -> str:
        return f"Group({self.value!r}, {len(self.elements)} elements)"


def _consecutive(elements, key: Callable) -> list[tuple[object, list]]:
    """Runs of elements with the same key, keeping the given order."""
    # groupby works in C; with an attrgetter as ``key`` (a projection), the
    # whole run is (perf review, 2026-12-19: 50 000 elements, 30 → 8 ms).
    return [(k, list(run)) for k, run in groupby(elements, key)]


def _coarser(runs: list[tuple[object, list]], key: Callable) -> list[tuple[object, list]]:
    """Consecutive runs whose values have the same ``key`` made one."""
    found: list[tuple[object, list]] = []
    for value, items in runs:
        k = key(value)
        if found and found[-1][0] == k:
            found[-1][1].extend(items)
        else:
            found.append((k, items))
    return found


def day_title(day: date) -> str:
    """« Samedi 19 décembre 2026 »."""
    text = f"{DAYS_FR[day.weekday()]} {day.day} {MONTHS_FR[day.month - 1]} {day.year}"
    return text[0].upper() + text[1:]


class DataType:
    """The handling of one data type, for every attribute of that type."""

    name = ""
    rank = 5  # Its place in the suggestions: most useful first.
    in_free_text = True  # Its values are offered for any typed text.
    also_a_name = True  # A text it reads may also be a file name.

    def levels(self, attribute: Attribute) -> tuple[Level, ...]:
        return (Level(attribute.label, attribute.words),)

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        """Its values among the elements shown, most useful first."""
        return []

    def parse(self, text: str) -> Condition | None:
        """A typed text read as a value of this type (« 2024 », « .heic »)."""
        return None

    def free(self, s: Suggester, attribute: Attribute, text: str) -> Suggestion | None:
        """Any text as a value (a name): None if the type takes no free text."""
        return None

    def hints(self, s: Suggester, folded: str) -> list[Suggestion]:
        """Values whose words start with what is typed (« vid » → Vidéos)."""
        return []

    def groups(self, attribute: Attribute, level: Level, elements) -> list[Group] | None:
        """The elements, in their order, in groups of one value at ``level``
        (None: this type does not group)."""
        return None

    def grouped_levels(self, attribute: Attribute) -> tuple[Level, ...]:
        """The levels it groups by, finest first (none by default)."""
        return ()


class DateType(DataType):
    name = "date"
    rank = 1
    also_a_name = False

    def levels(self, attribute: Attribute) -> tuple[Level, ...]:
        return (Level("Année", ("annee", "annees", "an", "date"), "year"),
                Level("Mois", ("mois",), "month"),
                Level("Jour", ("jour",), "day", offered=False))

    def grouped_levels(self, attribute: Attribute) -> tuple[Level, ...]:
        return tuple(reversed(self.levels(attribute)))  # Day, month, year.

    def groups(self, attribute: Attribute, level: Level, elements) -> list[Group] | None:
        """By day, month or year: runs of the same value (the view is in date order)."""
        from .origins import origin_of
        read, key = origin_of(attribute.key).read, attribute.key
        days = _consecutive(elements, read)  # By day first (in C), then days into months or years:
        # one date made per day, not per photo (2026-12-27: 50 000 photos by month, 38 → 8 ms).
        if level.key == "year":
            runs = _coarser(days, lambda n: date.fromordinal(n).year)

            def say(y):
                return replace(DateCriterion.year(y), attribute=key), str(y)
        elif level.key == "month":
            runs = _coarser(days, lambda n: date.fromordinal(n).replace(day=1))

            def say(d):
                return (replace(DateCriterion.month(d.year, d.month), attribute=key),
                        f"{MONTHS_FR[d.month - 1].capitalize()} {d.year}")
        else:
            runs = days

            def say(n):
                day = date.fromordinal(n)
                return replace(DateCriterion.day(day), attribute=key), day_title(day)
        return [Group(value, items, say) for value, items in runs]

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        years, months = s.counted("date", _count_dates)
        if level.key == "year":
            return [Suggestion(DateCriterion.year(y), n) for y, n in sorted(years.items(), reverse=True)]
        return [Suggestion(DateCriterion.month(y, m), n) for (y, m), n in sorted(months.items(), reverse=True)]

    def parse(self, text: str) -> Condition | None:
        term, folded = text.strip(), fold(text.strip())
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
            pass  # Not a valid date.
        return None


def _count_dates(s: Suggester):
    """By day (cheap), then the few distinct days carried to month and year."""
    years: Counter[int] = Counter()
    months: Counter[tuple[int, int]] = Counter()
    for day, n in Counter(map(attrgetter("day"), s.elements)).items():
        d = date.fromordinal(day)
        years[d.year] += n
        months[(d.year, d.month)] += n
    return years, months


class PathType(DataType):
    name = "path"
    rank = 0

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        folders = s.counted("path", _count_folders)
        ordered = sorted(folders, key=lambda f: (-folders[f], f.name.lower()))
        return [Suggestion(FolderCriterion(f), folders[f], detail=f.parent.name) for f in ordered]


def _count_folders(s: Suggester) -> Counter[Path]:
    """Per direct folder (by text: cheap), then carried up to the root over
    the few distinct folders only."""
    direct = Counter(zip(map(attrgetter("folder_text"), s.elements), map(attrgetter("root"), s.elements)))
    folders: Counter[Path] = Counter()
    for (folder_text, root), n in direct.items():
        folder = Path(folder_text)
        while True:
            folders[folder] += n
            if folder == root or folder.parent == folder:
                break
            folder = folder.parent
    return folders


class FileType(DataType):
    """The type of a file: its kind (Photos, Vidéos…), then its extension."""

    name = "filetype"
    rank = 2

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        kinds, extensions = s.counted("filetype", _count_types)
        return ([Suggestion(KindCriterion(k), kinds[k]) for k in Kind if kinds[k]]
                + [Suggestion(ExtensionCriterion(e), n, group="Par extension")
                   for e, n in extensions.most_common()])

    def parse(self, text: str) -> Condition | None:
        folded = fold(text.strip())
        if folded in _KIND_WORDS:
            return KindCriterion(_KIND_WORDS[folded])
        if re.fullmatch(r"\.[a-z0-9]{1,6}", folded):  # « .heic »
            return ExtensionCriterion(folded)
        return None

    def hints(self, s: Suggester, folded: str) -> list[Suggestion]:
        kinds, _ = s.counted("filetype", _count_types)
        return [Suggestion(KindCriterion(kind), kinds[kind]) for word, kind in _KIND_WORDS.items()
                if len(folded) >= 2 and word.startswith(folded) and kinds[kind]]


def _count_types(s: Suggester):
    kinds = Counter(map(attrgetter("kind"), s.elements))
    extensions = Counter(map(attrgetter("extension"), s.elements))
    extensions.pop("", None)
    return kinds, extensions


class CollectionType(DataType):
    name = "collection"
    rank = 3

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        """Albums holding some of the photos shown, fullest first, then the
        rules, not counted: a rule's count is a whole search, made when it
        is chosen."""
        paths = s.paths()
        albums = [Suggestion(c, len(s.members(c) & paths)) for c in s.collections if c.is_album]
        albums = sorted((a for a in albums if a.count), key=lambda a: (-a.count, a.criterion.name.lower()))
        rules = sorted((c for c in s.collections if not c.is_album), key=lambda c: c.name.lower())
        return albums + [Suggestion(c, None) for c in rules]


class PersonType(DataType):
    name = "person"
    rank = 2

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        """The people on some of the photos shown, most often first."""
        paths = s.paths()
        found = [Suggestion(p, len(s.members(p) & paths)) for p in s.people]
        return sorted((f for f in found if f.count), key=lambda f: (-f.count, f.criterion.name.lower()))


class ThingType(DataType):
    name = "thing"
    rank = 2

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        """The things confirmed on some of the photos shown, most often first."""
        paths = s.paths()
        found = [Suggestion(t, len(s.members(t) & paths)) for t in s.things]
        return sorted((f for f in found if f.count), key=lambda f: (-f.count, f.criterion.name.lower()))


class TagType(DataType):
    """The subjects of a kind of tag (core/search.TagCriterion): those on
    some of the photos shown, most often first."""

    name = "tag"
    rank = 2

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        paths = s.paths()
        found = [Suggestion(t, len(s.members(t) & paths)) for t in s.tags.get(attribute.key, ())]
        return sorted((f for f in found if f.count), key=lambda f: (-f.count, f.criterion.name.lower()))


class StarsType(DataType):
    name = "stars"
    rank = 4
    in_free_text = False

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        """At least ★, ★★, ★★★, among the photos shown (one search each)."""
        if s.resolver is None:
            return []
        paths = s.paths()
        found = []
        for stars in (1, 2, 3):
            condition = RatingCriterion(stars, attribute.key)
            count = len(s.members(condition) & paths)
            if count:
                found.append(Suggestion(condition, count))
        return found


class TextType(DataType):
    name = "text"
    rank = 9
    in_free_text = False

    def parse(self, text: str) -> Condition | None:
        return NameCriterion(text.strip()) if text.strip() else None

    def written(self, s: Suggester, attribute: Attribute) -> bool:
        """Some of the elements have words there: every file a name, few a comment."""
        return attribute.key == NameCriterion.attribute or bool(s.count(NameCriterion("", attribute.key)))

    def free(self, s: Suggester, attribute: Attribute, text: str) -> Suggestion | None:
        if not text:
            return None
        condition = NameCriterion(text, attribute.key, attribute.label)
        return Suggestion(condition, s.count(condition))


class LabelsType(DataType):
    """Labels an element carries (what an analysis found: « voiture »)."""

    name = "labels"
    rank = 6
    in_free_text = False

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        known = s.counted(attribute.key, lambda s: _count_labels(s, attribute))
        return [Suggestion(LabelCriterion(label, attribute.key, attribute.label), n)
                for label, n in known.most_common()]

    def free(self, s: Suggester, attribute: Attribute, text: str) -> Suggestion | None:
        if not text:
            return None
        condition = LabelCriterion(text, attribute.key, attribute.label)
        return Suggestion(condition, s.count(condition))


def _count_labels(s: Suggester, attribute: Attribute) -> Counter[str]:
    """The labels found so far on the elements shown (an analysis may still
    be under way: they are counted again when asked again)."""
    from .origins import origin_of
    origin, found = origin_of(attribute.key), Counter()
    for e in s.elements:
        found.update(origin.known(e.path) or ())
    return found


class ChoiceType(DataType):
    """A value among a few, read on the element (the camera): its values,
    counted among the elements shown, most frequent first."""

    name = "choice"
    rank = 4

    def values(self, s: Suggester, attribute: Attribute, level: Level) -> list[Suggestion]:
        from .origins import origin_of
        from .search import ChoiceCriterion
        read = origin_of(attribute.key).read
        known = s.counted(attribute.key, lambda s: Counter(v for v in map(read, s.elements) if v))
        return [Suggestion(ChoiceCriterion(v, attribute.key, attribute.label), n)
                for v, n in known.most_common()]


DATA_TYPES: dict[str, DataType] = {
    t.name: t for t in (DateType(), PathType(), FileType(), CollectionType(), PersonType(), ThingType(), TagType(), StarsType(),
                        ChoiceType(), TextType(), LabelsType())
}


@dataclass(frozen=True)
class Attribute:
    """A searchable field of a trait (``Field.data`` set)."""

    trait: str
    field: str
    label: str
    words: tuple[str, ...]
    data: DataType

    @property
    def key(self) -> str:
        return f"{self.trait}.{self.field}"


@dataclass(frozen=True)
class Filter:
    """What the suggestions offer: an attribute at one of its levels
    (« Année », « Mois » of the date; « Note »)."""

    attribute: Attribute
    level: Level

    @property
    def name(self) -> str:
        return self.level.name

    @property
    def words(self) -> tuple[str, ...]:
        return self.level.words

    @property
    def trait(self) -> str:
        return self.attribute.trait

    @property
    def data(self) -> DataType:
        return self.attribute.data

    def values(self, s: Suggester) -> list[Suggestion]:
        return self.attribute.data.values(s, self.attribute, self.level)

    def free(self, s: Suggester, text: str) -> Suggestion | None:
        return self.attribute.data.free(s, self.attribute, text)

    @property
    def takes_free_text(self) -> bool:
        return type(self.attribute.data).free is not DataType.free


def attributes(schema: Schema) -> list[Attribute]:
    """The searchable attributes the schema declares, in its order."""
    found = []
    for trait in schema.traits.values():
        for f in trait.fields:
            if f.data in DATA_TYPES:
                found.append(Attribute(trait.name, f.name, f.label or f.name, f.words, DATA_TYPES[f.data]))
    return found


def filters(schema: Schema, traits: frozenset[str] | None = None) -> list[Filter]:
    """What the suggestions offer, most useful first: each level of each
    attribute whose trait is in play (None: all)."""
    found = [Filter(a, level) for a in attributes(schema) if traits is None or a.trait in traits
             for level in a.data.levels(a) if level.offered]
    return sorted(found, key=lambda f: f.data.rank)  # Stable: the schema's order within a rank.


@dataclass(frozen=True)
class Grouping:
    """How a view is cut into groups: an attribute at one of its levels."""

    attribute: Attribute
    level: Level

    @property
    def key(self) -> str:
        """Kept in the settings: « Datable.taken_at/day »."""
        return f"{self.attribute.key}/{self.level.key}"

    @property
    def label(self) -> str:
        """« Par jour »."""
        return f"Par {self.level.name.lower()}"

    def groups(self, elements) -> list[Group]:
        found = self.attribute.data.groups(self.attribute, self.level, elements)
        if found is None:
            raise ValueError(f"{self.attribute.label} does not group")
        return found


def grouping(attribute_key: str, level_key: str = "") -> Grouping:
    """The grouping by an attribute of the photo library, at a level (its
    first by default)."""
    attribute = next(a for a in photo_attributes() if a.key == attribute_key)
    levels = attribute.data.levels(attribute)
    return Grouping(attribute, next((l for l in levels if l.key == level_key), levels[0]))


def groupings(schema: Schema | None = None) -> list[Grouping]:
    """Every way a view may be grouped: each attribute whose data type
    groups, at each of its levels (a new one appears by itself)."""
    found = attributes(schema) if schema is not None else photo_attributes()
    return [Grouping(a, level) for a in found for level in a.data.grouped_levels(a)]


def grouping_of(key: str, schema: Schema | None = None) -> Grouping:
    """The grouping kept under ``key`` (Grouping.key); by day if it is no more."""
    return next((g for g in groupings(schema) if g.key == key), None) or by_day()


def by_day() -> Grouping:
    """The grid's grouping by default: the day the photo was taken."""
    return grouping("Datable.taken_at", "day")


@cache
def photo_attributes() -> tuple[Attribute, ...]:
    """The attributes of the photo library's schema (one kind of space so far)."""
    from .photolibrary import photo_schema
    return tuple(attributes(photo_schema()))


def read(text: str) -> Condition | None:
    """A typed text as a condition: the first data type that reads it, the
    most specific first (a date, a type), a name otherwise."""
    for attribute in sorted(photo_attributes(), key=lambda a: a.data.rank):
        found = attribute.data.parse(text)
        if found is not None:
            return found
    return None


def parse_term(text: str) -> Expression | None:
    """What the user typed, as a tag: a condition, or « -… » its exclusion."""
    term = text.strip()
    if not term:
        return None
    if term.startswith("-"):  # « -lzn »: everything but that.
        inner = parse_term(term[1:])
        return inner.negated() if inner is not None else None
    return read(term)


__all__ = ["Attribute", "DATA_TYPES", "DataType", "Filter", "Group", "Grouping", "Level",
           "Suggestion", "attributes", "by_day", "day_title", "filters", "grouping", "grouping_of",
           "groupings", "parse_term",
           "photo_attributes", "read"]

