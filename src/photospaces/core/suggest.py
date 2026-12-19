"""Suggestions while typing.

The search knows several kinds of filters (« facets »): folder, year, month,
type, name… The suggestions first make them known, then complete their
values, each with the number of elements it would keep among those shown:

- empty field: every facet (« Dossier : … », « Année : … »);
- « dos »: the facet whose name starts so; choosing it writes « Dossier : »;
- « Dossier : vac »: the folders whose name contains « vac »;
- « vac »: matching values of every facet, then « Nom : vac »;
- a leading « - » turns every suggestion into an exclusion.

Facets live in ``FACETS``: a new kind of filter (people, places, albums…)
is one more entry there, and appears in the suggestions by itself. Each is
declared by a trait (docs/05): it is offered only if some element shown
carries it (core/traits.py).

Built once per list of elements, then each keystroke costs a few
milliseconds on 10 000 elements.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from operator import attrgetter
from pathlib import Path

from .elements import Element, Kind
from .search import (
    _KIND_WORDS, CollectionCriterion, Criterion, DateCriterion, ExtensionCriterion,
    FolderCriterion, KindCriterion, NameCriterion, NotCriterion, RatingCriterion, _fold, parse_term,
)
from .traits import APPLICATION

MAX_PER_FACET = 4  # Free text: values shown per facet.
MAX_VALUES = 50  # One facet chosen: values listed.


@dataclass(frozen=True, slots=True)
class Suggestion:
    criterion: Criterion | None  # None: a facet to complete (see ``fill``).
    count: int | None  # Elements matched (None: not counted, a rule); for a facet, its number of values.
    detail: str = ""  # Shown after the label, e.g. the parent of a folder.
    fill: str = ""  # A facet: the text to put in the field, « Dossier : ».
    label: str = ""

    @property
    def text(self) -> str:
        return self.label or (self.criterion.label if self.criterion else "")


@dataclass(frozen=True)
class Facet:
    """A kind of filter. ``values`` lists its values present among the
    elements, most useful first; ``free`` builds a criterion from any text."""

    name: str
    words: tuple[str, ...]  # What the user may type to ask for it (folded).
    values: Callable[[Suggester], list[Suggestion]] = lambda s: []
    free: Callable[[Suggester, str], Suggestion | None] | None = None
    in_free_text: bool = True  # Its values are offered for free text.
    trait: str = APPLICATION  # The trait that declares it.


def _value_text(suggestion: Suggestion) -> str:
    """« Vacances » in « Dossier : Vacances »: what completion matches."""
    return _fold(suggestion.text.split(" : ", 1)[-1])


def _folder_values(s: Suggester) -> list[Suggestion]:
    folders = sorted(s.folders, key=lambda f: (-s.folders[f], f.name.lower()))
    return [Suggestion(FolderCriterion(f), s.folders[f], detail=f.parent.name) for f in folders]


def _year_values(s: Suggester) -> list[Suggestion]:
    return [Suggestion(DateCriterion.year(y), n) for y, n in sorted(s.years.items(), reverse=True)]


def _month_values(s: Suggester) -> list[Suggestion]:
    return [Suggestion(DateCriterion.month(y, m), n)
            for (y, m), n in sorted(s.months.items(), reverse=True)]


def _type_values(s: Suggester) -> list[Suggestion]:
    kinds = [Suggestion(KindCriterion(k), s.kinds[k]) for k in Kind if s.kinds[k]]
    extensions = [Suggestion(ExtensionCriterion(e), n) for e, n in s.extension_counts()]
    return kinds + extensions


def _collection_values(s: Suggester) -> list[Suggestion]:
    """Albums holding some of the photos shown, fullest first, then the rules,
    not counted: a rule's count is a whole search, made when it is chosen."""
    paths = {e.path for e in s.elements}
    albums = [Suggestion(c, len(c.members & paths)) for c in s.collections if c.is_album]
    albums = sorted((a for a in albums if a.count), key=lambda a: (-a.count, a.criterion.name.lower()))
    rules = sorted((c for c in s.collections if not c.is_album), key=lambda c: c.name.lower())
    return albums + [Suggestion(c, None) for c in rules]


def _rating_values(s: Suggester) -> list[Suggestion]:
    """At least ★, ★★, ★★★, among the photos shown (one search each)."""
    if s.ratings is None:
        return []
    paths = s.paths()
    found = []
    for stars, members in sorted(s.ratings().items()):
        count = len(members & paths)
        if count:
            found.append(Suggestion(RatingCriterion(stars, members), count))
    return found


def _name_free(s: Suggester, text: str) -> Suggestion | None:
    folded = _fold(text)
    return Suggestion(NameCriterion(text), sum(1 for n in s.names if folded in n)) if text else None


FACETS: list[Facet] = [
    Facet("Dossier", ("dossier", "dossiers", "repertoire"), _folder_values, trait="Stored"),
    Facet("Année", ("annee", "annees", "an", "date"), _year_values, trait="Datable"),
    Facet("Mois", ("mois",), _month_values, trait="Datable"),
    Facet("Type", ("type", "types", "format", "extension"), _type_values, trait="Stored"),
    Facet("Collection", ("collection", "collections", "album", "albums", "regle", "regles"),
          _collection_values, trait="Member"),
    Facet("Note", ("note", "notes", "etoile", "etoiles", "prefere", "preferees", "favori", "favoris"),
          _rating_values, in_free_text=False, trait="Rateable"),
    Facet("Nom", ("nom", "fichier"), free=_name_free, in_free_text=False, trait="Stored"),
]


class Suggester:
    def __init__(self, elements: list[Element],
                 collections: list[CollectionCriterion] = (),
                 traits: frozenset[str] | None = None,
                 ratings: Callable[[], dict[int, frozenset[Path]]] | None = None) -> None:
        """``collections``: album criteria bound to their photos, rule criteria
        (not bound: not counted); ``traits``:
        those of the elements (traits.element_traits), None for all;
        ``ratings()``: for 1, 2, 3, the photos with at least that many
        stars (Library.ratings)."""
        self.elements = elements
        self.ratings = ratings
        self._paths: frozenset[Path] | None = None
        self.facet_list = [f for f in FACETS if traits is None or f.trait in traits]
        self.collections = list(collections)
        # One pass per field, reading what each element already holds
        # (Element's worked-out fields); dates are counted by day, then the
        # few distinct days are carried to their month and year.
        self.names = list(map(attrgetter("folded_name"), elements))
        self.kinds = Counter(map(attrgetter("kind"), elements))
        self.extensions = Counter(map(attrgetter("extension"), elements))
        self.extensions.pop("", None)
        self.years: Counter[int] = Counter()
        self.months: Counter[tuple[int, int]] = Counter()
        for day, n in Counter(map(attrgetter("day"), elements)).items():
            d = date.fromordinal(day)
            self.years[d.year] += n
            self.months[(d.year, d.month)] += n
        # Count per direct folder (by text: cheap), then carry up to the root
        # over the few distinct folders only.
        direct = Counter(zip(map(attrgetter("folder_text"), elements), map(attrgetter("root"), elements)))
        self.folders: Counter[Path] = Counter()
        for (folder_text, root), n in direct.items():
            folder = Path(folder_text)
            while True:
                self.folders[folder] += n
                if folder == root or folder.parent == folder:
                    break
                folder = folder.parent
        self._values: dict[str, list[Suggestion]] = {}

    def paths(self) -> frozenset[Path]:
        """The paths of the elements, made once, when a facet needs them."""
        if self._paths is None:
            self._paths = frozenset(map(attrgetter("path"), self.elements))
        return self._paths

    def extension_counts(self) -> list[tuple[str, int]]:
        """Extensions present, most frequent first."""
        return self.extensions.most_common()

    def values(self, facet: Facet) -> list[Suggestion]:
        if facet.name not in self._values:
            self._values[facet.name] = facet.values(self)
        return self._values[facet.name]

    def facets(self, prefix: str = "") -> list[Suggestion]:
        """The facets (whose name or a word starts with ``prefix``)."""
        folded = _fold(prefix)
        found = []
        for facet in self.facet_list:
            if folded and not any(w.startswith(folded) for w in (_fold(facet.name),) + facet.words):
                continue
            count = len(self.values(facet))
            if facet.free is None and not count:
                continue  # Nothing to offer: no year without dated photos, etc.
            found.append(Suggestion(None, count, fill=f"{facet.name} : ",
                                    label=f"{facet.name} : …",
                                    detail="" if facet.free else _values_word(count)))
        return found

    def suggest(self, text: str) -> list[Suggestion]:
        term = text.strip()
        negate = term.startswith("-")
        if negate:
            term = term[1:].strip()
        found = self._readings(term) if term else self.facets()
        if negate:
            found = [
                Suggestion(NotCriterion(s.criterion), s.count, s.detail) if s.criterion
                else Suggestion(None, s.count, s.detail, "-" + s.fill, "Sauf " + s.label.lower())
                for s in found
            ]
        return found

    def _readings(self, term: str) -> list[Suggestion]:
        facet, rest = _split_facet(term, self.facet_list)
        if facet is not None:
            return self._complete(facet, rest)
        folded = _fold(term)
        found: list[Suggestion] = []
        parsed = parse_term(term)
        if isinstance(parsed, (DateCriterion, ExtensionCriterion)):
            found.append(Suggestion(parsed, sum(1 for e in self.elements if parsed.matches(e))))
        found += self.facets(term)
        for word, kind in _KIND_WORDS.items():  # « vid » → Vidéos, before other values.
            if len(folded) >= 2 and word.startswith(folded) and self.kinds[kind]:
                found.append(Suggestion(KindCriterion(kind), self.kinds[kind]))
        for facet in self.facet_list:
            if facet.in_free_text:
                matching = [v for v in self.values(facet) if folded in _value_text(v)]
                found += matching[:MAX_PER_FACET]
        if not isinstance(parsed, DateCriterion):
            found.append(_name_free(self, term))
        return _unique(found)

    def _complete(self, facet: Facet, rest: str) -> list[Suggestion]:
        folded = _fold(rest)
        values = [v for v in self.values(facet) if folded in _value_text(v)][:MAX_VALUES]
        if facet.free is not None and rest:
            values.insert(0, facet.free(self, rest))
        return values


def _values_word(count: int) -> str:
    return f"{count} valeur" if count <= 1 else f"{count} valeurs"


def _split_facet(term: str, facets: list[Facet]) -> tuple[Facet | None, str]:
    """« Dossier : vac », « dossier:vac » → (Dossier, « vac »)."""
    m = re.match(r"\s*([^:]+?)\s*:\s*(.*)$", term)
    if m:
        word = _fold(m[1])
        for facet in facets:
            if word == _fold(facet.name) or word in facet.words:
                return facet, m[2]
    return None, term


def _unique(found: list[Suggestion]) -> list[Suggestion]:
    seen, unique = set(), []
    for s in found:
        key = s.criterion if s.criterion is not None else s.fill
        if key not in seen:
            seen.add(key)
            unique.append(s)
    return unique


__all__ = ["FACETS", "Facet", "Suggester", "Suggestion"]
