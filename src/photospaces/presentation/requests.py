"""A request written in one's own words (« ! un diaporama de Lucie à Granville en 2023 »).

Read by rules, here, in a few milliseconds, nothing sent anywhere: the names the
library knows, days, stars, types make the criteria; the actions say themselves how
they are asked for (``ActionSpec.said``) and which value they hear (``Choices.heard``).
Measured on 60 requests (docs/07): small language models did no better.

A ``Request`` is what was understood, never done by itself: the interface shows it, the
person says yes. What was not understood is said, word for word (``unread``). Nothing
here throws a photo away, nor sends one: such a request is answered (``refused``).

No Qt.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import NamedTuple

from photospaces.core.elements import Kind
from photospaces.core.folding import fold
from photospaces.core.search import MONTHS_FR, All, DateCriterion, Expression, KindCriterion, Not, RatingCriterion
from photospaces.core.suggest import folder_criteria, known_criteria

from .actions import ACTIONS, SAY, ActionContext, ActionSpec, Invocation

# Words that say nothing of which photos, once the action is known.
FILLER = frozenset("""
a ai aimerai aimerais aller alors as au aurais aux avait avec avez avoir avons ayant beaucoup belle beau bien
bonjour ca ce cela celle celui cet cette ceux chez cherche chercher comme contient dan dans de dehors des deux
donne donner dont du elle elles en encore ensemble entre es est et etai etaient etait ete etes eu faire fai fais fait
faites fait faut film ici il ils image images j jai je jolie jour jusqu l la le les leur leurs lui m ma mai mais me
meme merci mes met mets mettre moi mois moment mon montre montrer montrez n ne nos note notre nou nous on ont ou par
partout pas peu peut peux photo photos fotos foto photographie plait plaît plus possible pour pourrai pourrais pouvez
prend prendre pri pris prise prises puis qu quand que quel quelle quelles quels qui quoi reste retrouve retrouver
revoir s sa san sans sauf se selon ses si sil sont son sous sur svp t ta tes ton tou tous tout toute toutes tu un une
va vers veux veut video videos voi voici voir voudrai voudrais vous vu vue y annee an album dossier
celles ceci comment ces ci adore cote viens venir vient quelque quelques seulement uniquement juste fois tire
""".split())
JOINERS = frozenset("de du des la le les l d a au aux et en".split())  # In a name, not needed.
QUOTES = " «»\"“”'.!?"


def _aligned(text: str) -> str:
    """Folded, one character for one: a place in it is the same place in the text."""
    return "".join((fold(c) or " ")[0] for c in text.replace("’", "'"))


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word[-1] in "sx" else word


FILLERS = FILLER | {_stem(w) for w in FILLER}


class Word(NamedTuple):
    stem: str
    start: int
    end: int


class Found(NamedTuple):
    """A known name in a sentence: where, what bears it, and whether it is left out (« sans Paul »)."""

    word: int
    things: list
    out: bool


class Sentence:
    """A request being read: each reader takes its words, those left are said to the person."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.folded = _aligned(text)
        self.words = [Word(_stem(m[0]), m.start(), m.end()) for m in re.finditer(r"[^\W_]+", self.folded)]
        self.taken: set[int] = set()

    def take(self, pattern: str) -> re.Match | None:
        """The first place ``pattern`` matches words not taken yet; they are taken."""
        for m in re.finditer(pattern, self.folded):
            inside = {i for i, w in enumerate(self.words) if w.start < m.end() and w.end > m.start()}
            if inside and not inside & self.taken:
                self.taken |= inside
                return m
        return None

    def said(self, m: re.Match, group: str) -> str:
        """A part of a match, as the person wrote it."""
        return self.text[m.start(group):m.end(group)].strip(QUOTES)

    def find(self, names: Iterable[tuple[str, object]], once: bool = False) -> list[Found]:
        """The known names it holds, the longest first, a slip of the finger forgiven;
        in the order they are written. ``once``: the first one alone is taken."""
        known: dict[tuple[str, ...], list] = {}
        for name, thing in names:
            stems = [_stem(w) for w in re.findall(r"[^\W_]+", _aligned(re.sub(r"\s*\([^)]*\)$", "", name)))]
            stems = tuple(s for s in stems if s not in JOINERS) or tuple(stems)
            if stems and not all(s in FILLERS for s in stems):
                known.setdefault(stems, []).append(thing)
        read = self._corrected({s for stems in known for s in stems})
        found = []
        for stems in sorted((k for k in known if read.issuperset_of(k)), key=len, reverse=True):
            while (at := self._place(stems, read)) is not None:
                found.append((at, stems))
                self.taken |= at
        found.sort(key=lambda f: min(f[0]))
        if once:
            for at, _ in found[1:]:
                self.taken -= at
            found = found[:1]
        return [Found(min(at), known[stems], self._left_out(min(at))) for at, stems in found]

    def _corrected(self, stems: set[str]) -> _Read:
        read = _Read(w.stem for w in self.words)
        for i, word in enumerate(read):
            if len(word) > 4 and word not in stems and word not in FILLERS:
                close = [s for s in stems if s[0] == word[0] and abs(len(s) - len(word)) < 3]
                read[i] = next(iter(difflib.get_close_matches(word, close, 1, 0.85)), word)
        return read

    def _place(self, stems: tuple[str, ...], read: _Read) -> set[int] | None:
        """Where these words stand together, none taken."""
        free = [i for i in range(len(read)) if i not in self.taken]
        for first in (i for i in free if read[i] == stems[0]):
            at = {first}
            for stem in stems[1:]:
                near = [i for i in free if i not in at and read[i] == stem and abs(i - first) <= 2 * len(stems)]
                if not near:
                    break
                at.add(min(near, key=lambda i: abs(i - first)))
            else:
                return at
        return None

    def _left_out(self, at: int) -> bool:
        """« sans Paul », « sauf à Granville »."""
        before = [w.stem for w in self.words[:at]]
        while before and before[-1] in JOINERS:
            before.pop()
        return bool(before) and before[-1] in ("san", "sans", "sauf", "excepte")

    def between(self, a: int, b: int) -> set[str]:
        return {w.stem for w in self.words[a + 1:b]}

    def left(self) -> list[str]:
        """What nobody read, but for the words that say nothing."""
        return [self.text[w.start:w.end] for i, w in enumerate(self.words)
                if i not in self.taken and w.stem not in FILLERS and (len(w.stem) > 1 or w.stem.isdigit())]


class _Read(list):
    """The sentence's words, as names are looked for in it."""

    def issuperset_of(self, stems: tuple[str, ...]) -> bool:
        return all(s in self for s in stems)


@dataclass(frozen=True)
class Request:
    """What was understood of it."""

    text: str
    criteria: tuple[Expression, ...] = ()  # Which photos; none: those designated.
    invocation: Invocation | None = None  # What to do with them; none: to show them.
    count: bool = False  # « Combien… »: the answer is a number.
    unread: tuple[str, ...] = ()  # The words not understood, as written.
    notes: tuple[str, ...] = ()  # What else to say of it.
    refused: str = ""  # Why it is not done from here.

    @property
    def understood(self) -> bool:
        return bool(self.criteria or self.invocation or self.refused)

    @property
    def subject(self) -> str:
        """Which photos, in a few words: « Lucie · Granville · 2023 »."""
        return " · ".join(_short(c) for c in self.criteria)


def _short(criterion: Expression) -> str:
    if isinstance(criterion, Not):
        return f"sans {_short(criterion.part)}"
    return criterion.label.split(" : ", 1)[-1]


# -- which photos: one reader for each kind of criterion -----------------------------------


class Reader:
    def read(self, sentence: Sentence, notes: list[str]) -> list[Expression]:
        raise NotImplementedError


class Names(Reader):
    """The people, places, events, albums, things known. Several people: together,
    unless « ou »; two places, two events: one or the other (a photo has one)."""

    def __init__(self, named: Iterable[tuple[str, Expression]], unused: Iterable[str] = ()) -> None:
        """``unused``: words of the vocabulary no photo bears yet (« Bateau »)."""
        self.names = [*named, *((name, name) for name in unused)]

    def read(self, sentence: Sentence, notes: list[str]) -> list[Expression]:
        found: list[Expression] = []
        people: list[tuple[int, Expression]] = []
        for word, things, out in sentence.find(self.names):
            first = things[0]
            if isinstance(first, str):
                notes.append(f"Aucune photo n'est encore dite « {first} ».")
            elif out:
                found.append(Not(first))
            elif first.data == "person":
                people.append((word, first))
            else:  # Two places of the same name: either.
                found += [t for t in things if not isinstance(t, str) and t.attribute == first.attribute]
        if len(people) > 1 and not any("ou" in sentence.between(a[0], b[0]) for a, b in zip(people, people[1:])):
            return [All(tuple(dict.fromkeys(c for _, c in people))), *found]
        return [c for _, c in people] + found


MONTHS = {fold(name): i + 1 for i, name in enumerate(MONTHS_FR)}
MONTH = rf"(?P<month>{'|'.join(MONTHS)})"
YEAR = r"(?:19|20)\d\d"
SEASONS = {"printemps": (3, 20), "ete": (6, 21), "automne": (9, 22), "hiver": (12, 21)}
LAST = r"(?:derniere?|passee?)"


class Dates(Reader):
    """« 2023 », « juillet 2019 », « le 14 juillet 2024 », « entre 2015 et 2018 », « l'été dernier »."""

    def __init__(self, today: date | None = None) -> None:
        self.today = today or date.today()

    def read(self, sentence: Sentence, notes: list[str]) -> list[Expression]:
        found = []
        for pattern, made in self._ways():
            while (m := sentence.take(pattern)) is not None:
                try:
                    found.append(made(m))
                except ValueError:  # « 31 février 2020 ».
                    notes.append(f"« {sentence.text[m.start():m.end()]} » n'est pas une date.")
        if (m := sentence.take(rf"\b{MONTH}\b")) is not None:
            notes.append(f"De quelle année, « {sentence.text[m.start():m.end()]} » ? Dites-la aussi.")
        return found

    def _ways(self) -> Iterable[tuple[str, Callable[[re.Match], DateCriterion]]]:
        today, year, month = self.today, DateCriterion.year, DateCriterion.month
        before = today.replace(day=1) - timedelta(days=1)
        return (
            (rf"\b(?P<day>\d{{1,2}})(?:er)? {MONTH} (?P<year>{YEAR})\b",
             lambda m: DateCriterion.day(date(int(m["year"]), MONTHS[m["month"]], int(m["day"])))),
            (rf"\b(\d{{1,2}})/(\d{{1,2}})/({YEAR})\b",
             lambda m: DateCriterion.day(date(int(m[3]), int(m[2]), int(m[1])))),
            (rf"\b{MONTH} (?:de )?(?P<year>{YEAR})\b", lambda m: month(int(m["year"]), MONTHS[m["month"]])),
            (rf"\b(?:entre|de) ({YEAR}) (?:et|a) ({YEAR})\b", lambda m: _years(*sorted((int(m[1]), int(m[2]))))),
            (rf"\b(?:depuis|a partir de) ({YEAR})\b", lambda m: _years(int(m[1]), max(int(m[1]), today.year))),
            (rf"\bapres ({YEAR})\b", lambda m: _years(int(m[1]) + 1, max(int(m[1]) + 1, today.year))),
            (rf"\bavant ({YEAR})\b", lambda m: DateCriterion(date(1826, 1, 1), date(int(m[1]) - 1, 12, 31),
                                                             f"avant {m[1]}", "Période")),
            (rf"\b(?P<season>{'|'.join(SEASONS)}) (?:de )?(?P<year>{YEAR})\b",
             lambda m: self._season(m["season"], int(m["year"]))),
            (rf"\b(?P<season>{'|'.join(SEASONS)}) {LAST}\b|\bcet(?:te)? (?P<this>ete|hiver|automne)\b",
             lambda m: self._last_season(m["season"] or m["this"])),
            (r"\b(?:cette annee|de l'annee)\b", lambda m: year(today.year)),
            (rf"\b(?:annee {LAST}|an {LAST})\b", lambda m: year(today.year - 1)),
            (rf"\bmois {LAST}\b", lambda m: month(before.year, before.month)),
            (r"\bce mois(?:[- ]ci)?\b", lambda m: month(today.year, today.month)),
            (r"\baujourd'hui\b", lambda m: DateCriterion.day(today)),
            (r"\bhier\b", lambda m: DateCriterion.day(today - timedelta(days=1))),
            (rf"\b({YEAR})\b", lambda m: year(int(m[1]))),
        )

    def _season(self, name: str, year: int) -> DateCriterion:
        month, day = SEASONS[name]
        start = date(year, month, day)
        last = month + 3
        end = date(year + (last > 12), (last - 1) % 12 + 1, 19 if last > 12 else 20)
        said = {"ete": "été"}.get(name, name)
        return DateCriterion(start, end, f"{said} {year}", "Période")

    def _last_season(self, name: str) -> DateCriterion:
        """The latest one begun."""
        this = self._season(name, self.today.year)
        return this if this.start <= self.today else self._season(name, self.today.year - 1)


def _years(first: int, last: int) -> DateCriterion:
    if first == last:
        return DateCriterion.year(first)
    return DateCriterion(date(first, 1, 1), date(last, 12, 31), f"{first} – {last}", "Période")


class Kinds(Reader):
    def read(self, sentence: Sentence, notes: list[str]) -> list[Expression]:
        return [KindCriterion(Kind.VIDEO)] if sentence.take(r"\b(?:videos?|films?)\b") else []


class Ratings(Reader):
    """« mes plus belles photos », « à deux étoiles »."""

    def read(self, sentence: Sentence, notes: list[str]) -> list[Expression]:
        if (m := sentence.take(r"\b(1|2|3|une?|deux|trois) etoiles?\b")) is not None:
            return [RatingCriterion({"1": 1, "2": 2, "3": 3, "deux": 2, "trois": 3}.get(m[1], 1))]
        if sentence.take(r"\bplus belles?\b|\bmeilleure?s?\b|\bpreferee?s?\b"):
            return [RatingCriterion(3)]
        return [RatingCriterion(1)] if sentence.take(r"\b(?:favori(?:te)?s?|etoilees?)\b") else []


def readers(library) -> list[Reader]:
    """Those that know what this library knows."""
    known = known_criteria(library)
    used = {name for name, _ in known["Shows.things"]}
    return [Names([c for found in known.values() for c in found] + folder_criteria(library),
                  [c.name for c in library.things.categories if c.name not in used]),
            Dates(), Kinds(), Ratings()]


# -- what to do ----------------------------------------------------------------------------

SHOWN = r"\b(?:montre\w*|cherche\w*|(?:re)?trouve\w*|(?:re)?voir|affiche\w*|ou sont|y a[- ]t[- ]il|combien)\b"
COUNTED = r"\bcombien\b|\bnombre de\b"
DESCRIBED = r"\b(?:les|des|toutes(?: les)?|mes) (?:photos|images|videos)\b|\bcelles de\b"  # Photos named by what they are.

REFUSED = (  # What is not done from here, and how to do it.
    (r"\b(?:supprim\w+|effac\w+|detrui\w+|jette[sz]?|jeter|jetez|poubelle|corbeille)\b(?!.*\b(?:etoile|commentaire))",
     "Je ne jette rien d'ici : cochez les photos, puis « Corbeille »."),
    (r"\b(?:envoi\w*|envoy\w+|mail|mails|courriels?|facebook|whatsapp|instagram|publi(?:e|er|ez))\b",
     "Je n'envoie rien. Un PDF ou une page Web (« Partager ») se joint ensuite à un courriel."),
)

Offered = Callable[[ActionSpec, bool], bool]  # Whether an action can be offered; on photos described, or designated.


@dataclass
class Requests:
    """Reads the requests: ``readers`` say which photos, the registry of actions what to do."""

    readers: Sequence[Reader]
    context: ActionContext = field(default_factory=ActionContext)  # The values the actions know.
    offered: Offered = lambda spec, described: True

    def read(self, text: str) -> Request:
        folded = _aligned(text)
        for pattern, why in REFUSED:
            if re.search(pattern, folded):
                return Request(text, refused=why)
        missing: ActionSpec | None = None
        for spec in self._asked(folded):
            found = self._with(text, spec)
            if isinstance(found, Request):
                return found
            missing = missing or found
        sentence, notes = Sentence(text), []
        if missing is not None:
            sentence.take(missing.said)
            notes = [f"« {missing.name.rstrip('…')} » : il faut {missing.choices.noun or 'une valeur'} que je connaisse."]
        count = bool(sentence.take(COUNTED))
        while sentence.take(SHOWN):
            pass
        return replace(self._request(sentence, notes), count=count)

    def photos(self, text: str) -> Request:
        """Which photos it names, whatever is asked of them."""
        sentence = Sentence(text)
        for pattern in (COUNTED, SHOWN):
            while sentence.take(pattern):
                pass
        return self._request(sentence)

    def _asked(self, folded: str) -> list[ActionSpec]:
        """The actions whose own words are in it, the first written first; what says something
        of the photos is not meant where they are looked for (« montre celles où on était en Italie »)."""
        shown = re.search(SHOWN, folded)
        found = []
        for order, spec in enumerate(ACTIONS):
            if spec.said and (m := re.search(spec.said, folded)):
                if not (shown and shown.start() < m.start() and spec.choices is not None):
                    found.append((m.start(), m.start() - m.end(), order, spec))
        return [f[-1] for f in sorted(found, key=lambda f: f[:3])]

    def _with(self, text: str, spec: ActionSpec) -> Request | ActionSpec | None:
        """The request, if it is ``spec`` that is asked; ``spec`` itself if its value is
        not known; None if it is not offered here."""
        sentence = Sentence(text)
        m = sentence.take(spec.said)
        argument, label = "", spec.name
        if m is not None and "name" in m.groupdict() and m["name"]:
            argument = sentence.said(m, "name")
            label = spec.free(argument)
        while sentence.take(spec.said):
            pass
        if spec.choices is not None:
            choice = spec.choices.heard(self.context, sentence)
            if choice is None:
                return spec
            argument, label = choice.argument, choice.label
        request = self._request(sentence)
        if request.criteria and spec.verb is SAY and not re.search(DESCRIBED, sentence.folded):
            # « C'est Paul, en 2019 »: said of the photos designated, not of all those of 2019.
            request = replace(request, criteria=(), unread=(*request.unread, *map(_short, request.criteria)))
        if not self.offered(spec, bool(request.criteria)):
            return None
        own = {_stem(_aligned(w)) for w in re.findall(r"\w+", spec.name)}  # « à gauche », said by the action.
        request = replace(request, unread=tuple(w for w in request.unread if _stem(_aligned(w)) not in own))
        return replace(request, invocation=Invocation(spec.id, argument, label))

    def _request(self, sentence: Sentence, notes: Iterable[str] = ()) -> Request:
        notes = list(notes)
        criteria = [c for reader in self.readers for c in reader.read(sentence, notes)]
        return Request(sentence.text, tuple(dict.fromkeys(criteria)), unread=tuple(sentence.left()), notes=tuple(notes))


__all__ = ["Dates", "Kinds", "Names", "Ratings", "Reader", "Request", "Requests", "Sentence", "readers"]
