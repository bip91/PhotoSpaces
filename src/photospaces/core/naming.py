"""Faces as members of views (docs/05, A16): what the analysis found
(core/faces.py, a computation) against what the person said (core/people.py,
facts), shown by the main page like photos.

A face is a member of a view as a photo is: the grid shows it (its extract),
the checks hold it (by its key: the photo and the face's number there), the
actions offered are its trait's (« Face »: name, leave unidentified, not
this person, see the photo). It is not an object of the universe: its facts
are the links its photo carries (« tagged » to a person, « unidentified »),
with its region.

Every face found is grouped by likeness once per analysis (``FaceIndex``):
naming does not group again. A face evidently someone's (core/evident) is
« recognised »: with her faces, her photos, the search, marked as such, never
a fact. A group where some faces are named Lucie
proposes « peut-être Lucie » for the others: the link between a person and
all her photos, recomputed (A16). No Qt; numpy only to group.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Generator, Iterable, Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from .ahead import Ahead, whole
from .evident import Evident
from .faces import Face, FaceCache, groups
from .proposals import Proposal
from .depicted import COVERS, UNIDENTIFIED, Tag, overlap
from .people import Person
from .tags import TAGGED
from .views import BaseSource

if TYPE_CHECKING:
    from .attributes import Group
    from .elements import Element
    from .library import Library

AT_ONCE = 2000  # So many faces are grouped at once (~0.1 s); more, later (``FaceIndex.later``).
STEP = 300  # So many faces are sorted out at a time, when it is done ahead (``FaceIndex.prepare``).
WAITING = -2  # A face not grouped yet.
FACE_TRAITS = frozenset({"Face", "Checkable"})  # « Voir la photo » is its own « Voir en grand ».


class FaceKey(NamedTuple):
    """A face's key in the checks and the grid: its photo, its number there."""

    path: Path
    k: int


@dataclass(frozen=True, eq=False)
class FaceMember:
    """A face, as a view shows it. ``state``: « named » (``person``),
    « unidentified », « recognised » (evidently ``proposal``'s person) or « unnamed »; ``likeness``: its group of faces alike
    (-1: alike to none; WAITING: not known yet), ``proposal``: who its group looks like (core/proposals)."""

    element: Element
    k: int
    face: Face
    state: str
    person: Person | None = None
    likeness: int = -1
    proposal: Proposal | None = None
    traits = FACE_TRAITS
    kind_word = ("visage", "visages")
    tile_proportions = 1.0  # A square extract.
    is_element = False  # A part of a photo.
    derived_from = None  # Never a version: its photo may be.
    caption = ""

    @property
    def key(self) -> FaceKey:
        return FaceKey(self.element.path, self.k)

    @property
    def region(self) -> tuple[float, float, float, float]:
        return self.face.region

    @property
    def path(self) -> Path:
        """Its photo's file (to see it large, to open it)."""
        return self.element.path

    # What the grid and the search ask of a member: its photo's.
    @property
    def name(self) -> str:
        return self.element.name

    @property
    def extension(self) -> str:
        return self.element.extension

    @property
    def sort_key(self):
        return self.element.sort_key


def grouped(found: list[tuple[Path, int, Face]]) -> dict[tuple[Path, int], int]:
    """The group of each face alike to others (may run in a worker thread)."""
    likeness = {}
    for g, members in enumerate(groups([f for _, _, f in found], [p for p, _, _ in found])):
        if len(members) > 1:
            for i in members:
                path, k, _ = found[i]
                likeness[(path, k)] = g
    return likeness


class FaceIndex:
    """Every face found (the cache), grouped by likeness once per analysis,
    and sorted out against the facts at each reading."""

    def __init__(self, cache: FaceCache, by: str | None = None) -> None:
        self.cache = cache
        self.by = by or f"faces:{cache.version}"  # The provenance of what it proposes.
        # Who groups them, when not here and now: given what was found, it calls ``take``
        # later (the page: a worker thread; 18 000 faces take seconds).
        self.later: Callable[[int, list], None] | None = None
        self._found: list[tuple[Path, int, Face]] = []
        self._found_for: int | None = None  # The cache's generation it was read at.
        self._whole = 0  # How many times every face was read (else those found since, added at the end).
        self._likeness: dict[tuple[Path, int], int] = {}
        self._for: int | None = None  # The generation grouped.
        self._evident = Evident()
        # Each face found as a member, with the person's word (None: not in the library), and
        # what it was made from: a gesture makes again those of its photos alone (measured
        # 2026-12-29 on 21 244 faces, 9 840 named: all of them took 400 ms, at every gesture).
        self._said: list[FaceMember | None] = []
        self._said_for = None
        self._people: dict[str, Person] = {}
        self._rejected: dict[str, list] = {}  # « Pas Lucie »: (person, region), by element.
        self._elements: list[Element | None] = []  # The photo of each face found, in ``_found``.
        self._placed_for = None
        self._followed = False  # A face is not as it was when they were last sorted out.
        self._places: dict[str, list[int]] = {}  # The faces of each element, in ``_found``.
        self._seq = 0  # Where the journal stood.
        self._read: list[FaceMember] = []
        self._read_for = None
        self._by_photo: dict[str | None, list[FaceMember]] = {}
        self._sorted: list[FaceMember] = []  # The faces of the library, sorted out, not grouped.
        self._sorted_for = None
        self._sorting_done = 0  # How many times they were sorted out: what is made of them holds as long.
        self._photos: dict[str, set[str]] = {}  # The photos each person is recognised on.
        self._counted: Counter = Counter()
        self._counted_for = None
        self._ahead = Ahead()
        self._ready_for = None  # What it was all worked out for once.

    # -- ahead of time: the first time takes seconds, a little at a time nobody sees it ------

    def behind(self, library: Library) -> bool:
        """Asked now, the faces would take long: many, and not worked out since the
        start, or since they were found or grouped."""
        if self._found_for is None:
            return self.cache.count()[1] > AT_ONCE
        return len(self._found) > AT_ONCE and self._ready_for != self._basis(library)

    def prepare(self, library: Library, seconds: float) -> bool:
        """Works at what ``members`` needs for about so long; True once there is nothing left."""
        state = (self.cache.generation, library.engine.changes, library.generation, id(library))
        return self._ahead.work(state, lambda: self._preparing(library), seconds)

    def _preparing(self, library: Library) -> Iterator[None]:
        yield from self._looking()
        yield
        self.regroup()
        yield
        yield from self._sorting(library)
        yield
        self.members(library)

    def _basis(self, library: Library) -> tuple:
        """What every face is sorted out again for, when it changes."""
        return self._whole, self._for, self.waiting, id(library)

    def _look(self) -> int:
        """The faces found."""
        if self.cache.generation != self._found_for:
            self._ahead.drop()  # Done here and now instead.
            whole(self._looking())
        return self._found_for

    def _looking(self) -> Iterator[None]:
        """Reads them; an analysis going on, those of the new photos alone."""
        now = self.cache.generation
        if now == self._found_for:
            return
        changed = self.cache.changed_since(self._found_for) if self._found_for is not None else None
        if changed is None or not {p for p, _, _ in self._found}.isdisjoint(changed):  # Or a photo looked at again.
            found = []
            for some in self.cache.reading():
                found += some
                yield
            self._found = found
            self._evident.start([f for _, _, f in self._found])
            self._whole += 1
        else:
            more = [(path, k, f) for path in changed for k, f in enumerate(self.cache.faces(path))]
            self._found += more
            self._evident.add([f for _, _, f in more])
        self._found_for = now

    @property
    def waiting(self) -> bool:
        """The faces are being grouped (later): the groups shown are those before."""
        return self._for != self.cache.generation

    def regroup(self) -> None:
        """The faces found changed (an analysis went on): group them again,
        unless their groups were kept; later if someone does it."""
        now = self._look()
        if now == self._for:
            return
        kept = self.cache.likeness()
        if kept is not None:
            self._likeness, self._for = kept, now
        elif self.later is not None and len(self._found) > AT_ONCE:
            self.later(now, list(self._found))  # A copy: more may be found meanwhile.
        else:
            self.take(now, grouped(self._found))

    def take(self, generation: int, likeness: dict[tuple[Path, int], int]) -> None:
        """The groups worked out from what was found at ``generation``; other
        faces found since: shown meanwhile, to be grouped again."""
        self._likeness, self._for = likeness, generation
        self._ahead.drop()
        if generation == self.cache.generation:
            self.cache.keep_likeness(likeness)

    def members(self, library: Library) -> list[FaceMember]:
        """Every face of a photo of the library, with what the person said of
        it; read again when the faces found, the facts or the library change."""
        self.regroup()
        found = self._sort_out(library)
        if self._sorting_done == self._read_for:
            return self._read
        self._read, self._read_for = _proposed(found, self._rejected, self.by), self._sorting_done
        self._by_photo = {}
        for m in self._read:
            self._by_photo.setdefault(m.element.id, []).append(m)
        return self._read

    def on(self, library: Library, element: Element) -> list[FaceMember]:
        """The faces of one photo."""
        self.members(library)
        return self._by_photo.get(element.id, [])

    def recognised(self, library: Library, person_id: str) -> set[str]:
        """The photos (their identities) a person is recognised on, not named there."""
        self._sort_out(library)
        return self._photos.get(person_id, set())

    def _sort_out(self, library: Library) -> list[FaceMember]:
        """Every face of a photo of the library: named, unidentified, evidently
        someone's, or to name; its group if known, not looked for: it takes seconds."""
        state = (self._look(), self._for, library.engine.changes, library.generation, id(library))
        if state != self._sorted_for:
            self._ahead.drop()
            whole(self._sorting(library))
        return self._sorted

    def _sorting(self, library: Library) -> Iterator[None]:
        state = (self._found_for, self._for, library.engine.changes, library.generation, id(library))
        if state == self._sorted_for:
            return
        if not (yield from self._follow(library)):  # A star given, a place said: nothing of a face.
            self._sorted_for = state
            return
        self._sorted = yield from self._recognise()
        self._sorting_done += 1
        self._followed = False
        self._sorted_for, self._ready_for = state, self._basis(library)
        self._photos = {}
        for m in self._sorted:
            if m.state == "recognised" and m.element.id is not None:
                self._photos.setdefault(m.proposal.subject, set()).add(m.element.id)

    def _recognise(self) -> Generator[None, None, list[FaceMember]]:
        """The faces evidently someone's, unless said not to be her, or she is
        already on the photo: nobody is there twice."""
        found = list(self._said)
        named: dict[str, list[int]] = {}
        on: set[tuple[str, str]] = set()
        for i, m in enumerate(found):
            if m is not None and m.person is not None:
                named.setdefault(m.person.id, []).append(i)
                on.add((m.element.id, m.person.id))
        yield from self._evident.following(named)
        for i, person, score in self._evident.among(named):
            m = found[i]
            if m is None or m.state != "unnamed" or (m.element.id, person) in on or _refused(m, person, self._rejected):
                continue
            on.add((m.element.id, person))
            found[i] = replace(m, state="recognised", proposal=Proposal(
                m.element, person, self._people[person].name, round(score, 3), self.by, m.face.region))
        return [m for m in found if m is not None]

    def _follow(self, library: Library) -> Generator[None, None, bool]:
        """Each face as the person says now: those of the photos a link of which
        changed, of a person renamed or gone, of the files that changed; then those
        not sorted out yet, some at a time (all of them once the groups changed). False: nothing changed."""
        engine, people = library.engine, {p.id: p for p in library.people}
        basis, touched = self._basis(library), set()
        if basis != self._said_for:
            self._said, self._elements, self._places, self._rejected = [], [], {}, {}
            self._said_for, self._placed_for, self._followed = basis, None, True
        else:
            touched |= engine.linked_since(self._seq)
            for new in people.keys() - self._people.keys():  # Someone's photos may have been linked before.
                touched.update(library.people.tagged(new))
            if other := {k for k, p in self._people.items() if people.get(k) != p}:
                touched |= {m.element.id for m in self._said
                            if m is not None and m.person is not None and m.person.id in other}
        self._people, self._seq = people, engine.event_seq()
        gone = False
        if self._placed_for != (library.generation, len(self._found)):
            moved, gone = self._place(library)
            touched |= moved
        # What was done of it by work ahead, then dropped, is still to be told.
        self._followed |= bool(touched & self._places.keys()) or gone or len(self._said) < len(self._found)
        self._settle(library, touched & self._places.keys())
        while len(self._said) < len(self._found):
            start = len(self._said)
            end = min(start + STEP, len(self._found))
            while end < len(self._found) and self._found[end][0] == self._found[end - 1][0]:
                end += 1  # A photo whole.
            self._said += [None] * (end - start)
            self._settle(library, {e.id for e in self._elements[start:end] if e is not None})
            yield
        return self._followed

    def _place(self, library: Library) -> tuple[set[str], bool]:
        """The photo of each face found, as the library has it now; None: folder closed, file
        gone or in the trash. The photos of those sorted out already that are not what they were; whether some are gone."""
        before, self._elements, self._places = self._elements, [], {}
        self._placed_for = (library.generation, len(self._found))
        by_file: dict[str, Path] = {}  # The file of each photo whose faces are shown.
        path = element = None
        for i, (file, _, _) in enumerate(self._found):
            if file is not path:
                path, element = file, library.get(file)
                if element is not None and element.id is not None \
                        and by_file.setdefault(element.id, element.path) != element.path:
                    element = None  # Another file of the same photo: the same faces, once.
            self._elements.append(element)
            if element is not None:
                self._places.setdefault(element.id, []).append(i)
        for gone in self._rejected.keys() - self._places.keys():
            del self._rejected[gone]
        changed, gone = set(), False
        for i, was in enumerate(before[:len(self._said)]):
            now = self._elements[i]
            if now is not was:
                self._said[i] = None
                if now is not None:
                    changed.add(now.id)
                else:
                    gone = True
        return changed, gone

    def _settle(self, library: Library, elements: set[str]) -> None:
        """The faces of these photos, as the person says."""
        people, likeness, alone = self._people, self._likeness, WAITING if self.waiting else -1
        said = library.people.said_on(e for e in elements if e is not None)
        for element_id in elements:
            named, nobody, rejected = [], [], []
            for nature, target, region in said.get(element_id, ()):
                if nature == UNIDENTIFIED:
                    nobody.append(region)
                elif target in people:
                    (named if nature == TAGGED else rejected).append((target, region))
            self._rejected.pop(element_id, None)
            if rejected:
                self._rejected[element_id] = rejected
            for i in self._places[element_id]:
                if i >= len(self._said):
                    break  # Not yet its turn.
                path, k, face = self._found[i]
                person = next((people[p] for p, region in named if overlap(region, face.region) >= COVERS), None)
                state = "named" if person is not None else "unidentified" if any(
                    overlap(region, face.region) >= COVERS for region in nobody) else "unnamed"
                self._said[i] = FaceMember(self._elements[i], k, face, state, person, likeness.get((path, k), alone))

    @property
    def grouping(self) -> int | None:
        """Which grouping of the faces is shown: another one, other groups."""
        return self._for

    def side_by_side(self, library: Library) -> dict[int, Beside]:
        """The groups of faces alike, set so that those likely of one person
        follow each other (asked 2026-12-29: several checked, named at once):
        near the same person named, else like each other. The most faces to
        name first; a person's: those proposed for her, then the nearest."""
        found = self.members(library)
        bands: dict[int, list[int]] = {}
        on: dict[str, set[str]] = {}
        for i, m in enumerate(self._said):
            if m is not None and m.likeness >= 0:
                bands.setdefault(m.likeness, []).append(i)
            if m is not None and m.person is not None:
                on.setdefault(m.element.id, set()).add(m.person.id)
        never = [(i, p) for e, people in on.items() for i in self._places[e]
                 if self._said[i].person is None for p in people]
        never += [(i, p) for e, said in self._rejected.items() for i in self._places[e]
                  for p, region in said if overlap(region, self._found[i][2].region) >= COVERS]
        proposed = {m.likeness: m.proposal.subject for m in found if m.state == "unnamed" and m.proposal is not None}
        waiting = Counter(m.likeness for m in found if m.state == "unnamed")
        near = dict(zip(bands, self._evident.near(list(bands.values()), never)))
        together: dict[object, list[int]] = {}  # The groups of each person, then of each family.
        for g in bands:
            person = proposed.get(g) or (near[g][0] if near[g] is not None else None)
            if person is not None:
                together.setdefault(person, []).append(g)
        alone = [g for g in bands if g not in proposed and near[g] is None]
        for k, family in enumerate(self._evident.families([bands[g] for g in alone])):
            together[k] = [alone[i] for i in family]
        order = {}
        rank = sorted(together, key=lambda key: (-sum(waiting[g] for g in together[key]), min(together[key])))
        for place, key in enumerate(rank):
            for g in together[key]:
                score = 2.0 if g in proposed else near[g][1] if near[g] is not None else 0.0
                order[g] = Beside((place, -score, -len(bands[g]), g),
                                  key if near[g] is not None and g not in proposed else None)
        return order

    def counts(self, library: Library) -> Counter:
        """Faces by state, and by person (her identity: named or recognised;
        « recognised:<identity> »: recognised alone). Never groups
        them: the action bar asks at every start, and grouping many takes seconds."""
        found = self._sort_out(library)
        if self._sorting_done != self._counted_for:
            counted = Counter()
            for m in found:
                counted[m.state] += 1
                if m.person is not None:
                    counted[m.person.id] += 1
                elif m.state == "recognised":
                    counted[m.proposal.subject] += 1
                    counted[f"recognised:{m.proposal.subject}"] += 1
            self._counted, self._counted_for = counted, self._sorting_done
        return self._counted

    def member(self, library: Library, key) -> FaceMember | None:
        return next((m for m in self.members(library) if m.key == key), None)

    def of_keys(self, library: Library, keys) -> list[FaceMember]:
        """The faces of these keys (the checks), by photo; those still there."""
        keys = set(keys)
        self.members(library)
        elements = map(library.get, sorted({key.path for key in keys}))
        return [m for e in elements if e is not None for m in self._by_photo.get(e.id, ()) if m.key in keys]


class Beside(NamedTuple):
    """Where a group of faces alike goes among the others, and the person it looks like, if any."""

    place: tuple
    person: str | None


def _refused(m: FaceMember, person_id: str, rejected: dict) -> bool:
    """Said not to be her (« Pas Lucie »)."""
    return any(p == person_id and overlap(region, m.face.region) >= COVERS
               for p, region in rejected.get(m.element.id, ()))


def depicting(library: Library, person_id: str) -> set[str]:
    """The photos (their identities) a person is on: said by the person, or
    evidently (core/evident), if faces are looked for."""
    said = {element for element, _ in library.engine.pairs(TAGGED, (person_id,))}
    faces = getattr(library, "faces", None)
    return said | faces.recognised(library, person_id) if faces is not None else said


def _proposed(found: list[FaceMember], rejected: dict, by: str = "faces") -> list[FaceMember]:
    """In each group of faces alike, the person most of its named faces are:
    proposed for the faces of the group not named yet, unless said not to be
    her (« Pas Lucie »: ``rejected``, by element)."""
    votes: dict[int, Counter] = {}
    people: dict[str, Person] = {}
    for m in found:
        if m.person is not None and m.likeness >= 0:
            votes.setdefault(m.likeness, Counter())[m.person.id] += 1
            people[m.person.id] = m.person
    if not votes:
        return found
    best = {g: people[c.most_common(1)[0][0]] for g, c in votes.items()}
    share = {g: c.most_common(1)[0][1] / sum(c.values()) for g, c in votes.items()}

    return [replace(m, proposal=Proposal(m.element, best[m.likeness].id, best[m.likeness].name,
                                         round(share[m.likeness], 3), by, m.face.region))
            if m.state == "unnamed" and m.likeness in best and not _refused(m, best[m.likeness].id, rejected) else m
            for m in found]


def tags(members: Iterable[FaceMember], person_id: str | None = None) -> list[Tag]:
    """The tags that name these faces: the element of each photo, the region;
    and, for a face proposed as ``person_id``, what proposed it (provenance)."""
    return [Tag(m.element.id, m.face.region,
                m.proposal.by if m.proposal is not None and m.proposal.subject == person_id else None)
            for m in members if m.element.id is not None]


# -- the views of faces: sources of the column, « Personnes » ------------------------------

@dataclass(frozen=True)
class FacesSource(BaseSource):
    """Faces, as a view of the main page: ``which`` « unnamed » (À nommer),
    « unidentified » (Non identifiés), or a person's (``person_id``): hers,
    those recognised (the least sure first, to look over), and those proposed for her (« Peut-être … »)."""

    which: str = "unnamed"
    person_id: str | None = None
    label: str = "À nommer"
    container = "Subject"
    keeps_order = True  # Its own order: by group of faces alike.
    shows_faces = True
    members = True
    kind_words = ("visage", "visages")
    checking_hint = "Cochez des visages pour dire qui c'est."
    feminine = False
    # The groups to name as set when the view was opened, and for which grouping: they do not
    # move while the person names them; the view chosen again sets them again.
    _beside: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def subject(self) -> str | None:
        """The person its line stands for (its « … » menu: presentation/kinds)."""
        return self.person_id

    @property
    def key(self) -> str:
        return f"faces:{self.person_id}" if self.person_id else f"faces:{self.which}"

    def tag(self, library: Library) -> str | None:
        if self.person_id:
            person = library.people.get(self.person_id)
            return f"Visages : {person.name if person else self.label}"
        return f"Visages : {self.label.lower()}"

    def empty_text(self, library: Library) -> str:
        if self.person_id:
            return "Aucun visage de cette personne ici."
        if self.which == "unidentified":
            return "Aucun visage laissé non identifié."
        return "Aucun visage à nommer.\nChoisissez « Reconnaître les visages… » pour en chercher."

    def as_rule(self, library: Library, query) -> None:
        return None  # Faces are not kept as a rule.

    def found(self, members: list, matches) -> list:
        return [m for m in members if matches(m.element)]  # A face is found by its photo.

    def photos_of(self, members: list) -> list:
        return list({id(m.element): m.element for m in members}.values())

    def checked(self, library: Library, selection) -> list:
        faces = getattr(library, "faces", None)
        return faces.of_keys(library, selection) if faces is not None else []

    def elements(self, library: Library) -> list[FaceMember]:
        faces = getattr(library, "faces", None)
        if faces is None:
            return []
        found = faces.members(library)
        # A group keeps its place whatever is named in it (decided 2026-12-20:
        # naming some faces of a row left the others jumping to the end): its
        # rank is its size among all the faces found, named or not.
        sizes = Counter(m.likeness for m in found if m.likeness >= 0)
        if self.person_id:
            mine = [m for m in found if m.person is not None and m.person.id == self.person_id]
            maybe = [m for m in found if m.state == "unnamed" and m.proposal is not None
                     and m.proposal.subject == self.person_id]
            evident = sorted((m for m in found if m.state == "recognised"
                              and m.proposal.subject == self.person_id), key=lambda m: m.proposal.score)
            return _in_groups(mine, sizes) + evident + _in_groups(maybe, sizes)
        mine = [m for m in found if m.state == self.which]
        if self.which != "unnamed":
            return _in_groups(mine, sizes)
        beside = self._set(library)
        last = (len(beside),)
        return sorted(mine, key=lambda m: (m.likeness < 0, beside[m.likeness].place if m.likeness in beside else last,
                                           m.likeness, m.element.sort_key))

    def _set(self, library: Library) -> dict[int, Beside]:
        """The groups side by side, as when the view was opened."""
        grouping = library.faces.grouping
        if self._beside.get("grouping", self) != grouping:
            self._beside.update(grouping=grouping, order=library.faces.side_by_side(library))
        self._beside["names"] = {p.id: p.name for p in library.people}
        return self._beside["order"]

    def to_name(self, members: list[FaceMember]) -> bool:
        """Not those alike to none, or not grouped yet: nothing to say of all at once."""
        return all(m.state == "unnamed" and m.likeness >= 0 for m in members)

    def likely_person(self, members: list[FaceMember]) -> tuple[str, str] | None:
        said = {(m.proposal.subject, m.proposal.name) if m.proposal is not None else self._likely(m.likeness)
                for m in members}
        return said.pop() if len(said) == 1 else None

    def _likely(self, likeness: int) -> tuple[str, str] | None:
        """The person (identity, name) a group of faces to name looks like."""
        beside = self._beside.get("order", {}).get(likeness)
        name = self._beside["names"].get(beside.person) if beside is not None else None
        return (beside.person, name) if name else None

    def groups(self, members: list[FaceMember]) -> list[Group]:
        """By group of faces alike (a person's: hers, then « Peut-être … »)."""
        from .attributes import Group
        found, run = [], []

        def close():
            if run:
                value = self._value(run[0])
                found.append(Group(value, list(run), lambda v: (None, v[1])))
                run.clear()
        for m in members:
            if run and self._value(m) != self._value(run[0]):
                close()
            run.append(m)
        close()
        return found

    def _value(self, m: FaceMember) -> tuple:
        """What makes a group one, and its title (the grid counts its faces)."""
        if self.person_id:
            if m.person is not None:
                return (0, m.person.name)
            if m.state == "recognised":
                return (1, "Reconnus automatiquement, les moins sûrs d'abord")
            return (2, f"Peut-être {m.proposal.name}")
        if m.likeness == WAITING:
            return (WAITING, "Regroupement des visages en cours…")
        if m.likeness < 0:
            return (-1, "Visages vus une seule fois")
        if m.proposal is not None:
            return (m.likeness, f"Visages semblables · peut-être {m.proposal.name}")
        likely = self._likely(m.likeness)
        return (m.likeness, f"Visages semblables · ressemblent à {likely[1]}" if likely else "Visages semblables")


def _in_groups(members: list[FaceMember], sizes: Counter) -> list[FaceMember]:
    """The largest groups of faces alike first (``sizes``: of every face
    found), then the faces alike to none; in a group, by date."""
    return sorted(members, key=lambda m: (m.likeness < 0, -sizes.get(m.likeness, 0), m.likeness,
                                          m.element.sort_key))
