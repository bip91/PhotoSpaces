"""Suggestions while typing.

The search offers filters: each searchable attribute at each of its levels
(core/attributes.py: « Dossier », « Année » and « Mois » of the date,
« Type », « Note »…). The suggestions first make them known, then complete
their values, each with the number of elements it would keep among those
shown:

- empty field: every filter (« Dossier : … », « Année : … »);
- « dos »: the filter whose name starts so; choosing it writes « Dossier : »;
- « Dossier : vac »: the folders whose name contains « vac »;
- « vac »: matching values of every filter, then « Nom : vac »;
- a leading « - » turns every suggestion into an exclusion.

A filter comes from the schema: a new field with a data type is one more
attribute, and appears in the suggestions by itself. It is offered only if
some element shown carries its trait (core/traits.py).

Values are counted when first asked, then each keystroke costs a few
milliseconds on 10 000 elements.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from operator import attrgetter
from pathlib import Path

from .attributes import Filter, Suggestion, filters, parse_term
from .elements import Element
from .folding import fold
from .search import (CollectionCriterion, Condition, FolderCriterion, Not, PersonCriterion, Resolver, TagCriterion,
                     ThingCriterion)

MAX_PER_FILTER = 4  # Free text: values shown per filter.
MAX_VALUES = 50  # One filter chosen: values listed.
MAX_SHOWN = 6  # Among the actions: values listed.


def _value_text(suggestion: Suggestion) -> str:
    """« Vacances » in « Dossier : Vacances »: what completion matches."""
    return fold(suggestion.text.split(" : ", 1)[-1])


def known_criteria(library) -> dict[str, list[tuple[str, Condition]]]:
    """Every value the person made or named, by its attribute: (its name alone, its criterion)."""
    return {
        "Depicts.people": [(p.name, PersonCriterion(p.id, p.name)) for p in library.people],
        "Located.places": [(p.name, TagCriterion(p.id, library.places.title(p.id))) for p in library.places],
        "Happened.events": [(e.name, TagCriterion(e.id, library.events.title(e.id), "Happened.events",
                                                  "Événement", "events")) for e in library.events],
        "Member.collections": [(c.name, CollectionCriterion(c.id, c.name, c.is_album)) for c in library.collections],
        "Shows.things": [(t.name, ThingCriterion(t.id, t.name)) for t in library.things],
    }


def folder_criteria(library) -> list[tuple[str, Condition]]:
    """The folders with photos, by the words of their names (« 2019-08 Bretagne » : « Bretagne »)."""
    named = ((re.sub(r"[\W\d_]+", " ", Path(folder).name).strip(), folder)
             for folder in sorted({e.folder_text for e in library.elements()}))
    return [(name, FolderCriterion(Path(folder))) for name, folder in named if len(name) > 2]


class Suggester:
    def __init__(self, elements: list[Element],
                 collections: list[CollectionCriterion] = (),
                 traits: frozenset[str] | None = None,
                 resolver: Resolver | None = None,
                 schema=None,
                 people: list[PersonCriterion] = (), things: list = (),
                 tags: dict | None = None) -> None:
        """``collections``: the albums and rules (albums counted, rules not:
        a rule's count is a whole search); ``traits``: those of the elements
        (traits.element_traits), None for all; ``resolver``: what the library
        tells of the values it holds (core/views.LibraryResolver; None: no
        such value is counted); ``schema``: where the attributes are
        declared (the photo library's by default)."""
        if schema is None:
            from .photolibrary import photo_schema
            schema = photo_schema()
        self.elements = elements
        self.collections = list(collections)
        self.people = list(people)  # The people named (counted among the photos shown).
        self.things = list(things)  # The things confirmed (core/things), likewise.
        self.tags = dict(tags or {})  # By attribute (« Located.places »): its subjects' criteria.
        self.resolver = resolver
        self.filter_list = filters(schema, traits)
        self._paths: frozenset[Path] | None = None
        self._counts: dict[str, object] = {}
        self._values: dict[str, list[Suggestion]] = {}

    def members(self, condition) -> frozenset[Path]:
        """The elements a condition on a value of the library matches."""
        return self.resolver.members(condition) if self.resolver is not None else frozenset()

    def count(self, condition) -> int | None:
        """How many of the elements shown it keeps (None: cannot tell here)."""
        if condition.needs_library:
            if self.resolver is None:
                return None
            return len(self.members(condition) & self.paths())
        test = condition.test()
        return sum(1 for e in self.elements if test(e))

    def counted(self, key: str, count: Callable[[Suggester], object]):
        """What a data type counts among the elements, once."""
        if key not in self._counts:
            self._counts[key] = count(self)
        return self._counts[key]

    def paths(self) -> frozenset[Path]:
        """The paths of the elements, made once, when a filter needs them."""
        if self._paths is None:
            self._paths = frozenset(map(attrgetter("path"), self.elements))
        return self._paths

    def values(self, f: Filter) -> list[Suggestion]:
        if f.name not in self._values:
            self._values[f.name] = f.values(self)
        return self._values[f.name]

    def values_of(self, attribute_key: str) -> list[Suggestion]:
        """The values of one attribute (« Stored.type »), at its first level."""
        chosen = next((f for f in self.filter_list if f.attribute.key == attribute_key), None)
        return self.values(chosen) if chosen is not None else []

    def facets(self, prefix: str = "") -> list[Suggestion]:
        """The filters (whose name or a word starts with ``prefix``)."""
        folded = fold(prefix)
        found = []
        for f in self.filter_list:
            if folded and not any(w.startswith(folded) for w in (fold(f.name),) + f.words):
                continue
            count = len(self.values(f))
            if not count and not (f.takes_free_text and f.data.written(self, f.attribute)):
                continue  # Nothing to offer: no year without dated photos, etc.
            found.append(Suggestion(None, count, fill=f"{f.name} : ", label=f"{f.name} : …",
                                    detail="" if f.takes_free_text else _values_word(count)))
        return found

    def suggest(self, text: str) -> list[Suggestion]:
        term = text.strip()
        negate = term.startswith("-")
        if negate:
            term = term[1:].strip()
        found = self._readings(term) if term else self.facets()
        if negate:
            found = [
                Suggestion(Not(s.criterion), s.count, s.detail) if s.criterion
                else Suggestion(None, s.count, s.detail, "-" + s.fill, "Sauf " + s.label.lower())
                for s in found
            ]
        return found

    def values_named(self, text: str, names: bool = False) -> list[Suggestion]:
        """The values ``text`` names, without the kinds of filters: « Lieu : Granville »;
        ``names``: also what the files' names contain."""
        term = text.strip()
        if not term or term.startswith("-"):
            return []
        return [s for s in self._readings(term) if s.criterion is not None and s.count != 0
                and (names or s.criterion.data != "text")][:MAX_SHOWN]

    def _readings(self, term: str) -> list[Suggestion]:
        chosen, rest = _split_filter(term, self.filter_list)
        if chosen is not None:
            return self._complete(chosen, rest)
        folded = fold(term)
        found: list[Suggestion] = []
        parsed = parse_term(term)
        reads_as = next((f.data for f in self.filter_list
                         if parsed is not None and f.data.name == parsed.data), None)
        if reads_as is not None and reads_as.name != "text":  # « 2024 », « .heic »: first.
            found.append(Suggestion(parsed, self.count(parsed)))
        found += self.facets(term)
        for data in {f.data.name: f.data for f in self.filter_list}.values():
            found += data.hints(self, folded)  # « vid » → Vidéos, before other values.
        for f in self.filter_list:
            if f.data.in_free_text:
                found += [v for v in self.values(f) if folded in _value_text(v)][:MAX_PER_FILTER]
        if reads_as is None or reads_as.also_a_name:
            found += [s for s in (f.free(self, term) for f in self.filter_list if f.takes_free_text)
                      if s is not None and (s.count or s.criterion.attribute == parsed.attribute)]
        return _unique(found)

    def _complete(self, chosen: Filter, rest: str) -> list[Suggestion]:
        folded = fold(rest)
        values = [v for v in self.values(chosen) if folded in _value_text(v)][:MAX_VALUES]
        if chosen.takes_free_text and rest:
            free = chosen.free(self, rest)
            if free is not None:
                values.insert(0, free)
        return values


def _values_word(count: int) -> str:
    return f"{count} valeur" if count <= 1 else f"{count} valeurs"


def _split_filter(term: str, filter_list: list[Filter]) -> tuple[Filter | None, str]:
    """« Dossier : vac », « dossier:vac » → (Dossier, « vac »)."""
    m = re.match(r"\s*([^:]+?)\s*:\s*(.*)$", term)
    if m:
        word = fold(m[1])
        for f in filter_list:
            if word == fold(f.name) or word in f.words:
                return f, m[2]
    return None, term


def _unique(found: list[Suggestion]) -> list[Suggestion]:
    seen, unique = set(), []
    for s in found:
        key = s.criterion if s.criterion is not None else s.fill
        if key not in seen:
            seen.add(key)
            unique.append(s)
    return unique


__all__ = ["Suggester", "Suggestion", "folder_criteria", "known_criteria"]
