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
naming does not group again. A group where some faces are named Lucie
proposes « peut-être Lucie » for the others: the link between a person and
all her photos, recomputed (A16). No Qt; numpy only to group.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from .faces import Face, FaceCache, groups
from .proposals import Proposal
from .people import Person, Tag, overlap
from .views import BaseSource

if TYPE_CHECKING:
    from .attributes import Group
    from .elements import Element
    from .library import Library

AT_ONCE = 2000  # So many faces are grouped at once (~0.1 s); more, later (``FaceIndex.later``).
WAITING = -2  # A face not grouped yet.
COVERS = 0.4  # A link's region covers a face when they are this much one (intersection over union).
FACE_TRAITS = frozenset({"Face", "Checkable"})  # « Voir la photo » is its own « Voir en grand ».


class FaceKey(NamedTuple):
    """A face's key in the checks and the grid: its photo, its number there."""

    path: Path
    k: int


@dataclass(frozen=True, eq=False)
class FaceMember:
    """A face, as a view shows it. ``state``: « named » (``person``),
    « unidentified » or « unnamed »; ``likeness``: its group of faces alike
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
        self._likeness: dict[tuple[Path, int], int] = {}
        self._for: int | None = None  # The generation grouped.
        self._read: list[FaceMember] = []
        self._read_for = None
        self._counted: Counter = Counter()
        self._counted_for = None

    def _look(self) -> int:
        """The faces found, read again if an analysis went on."""
        now = self.cache.generation
        if now != self._found_for:
            self._found, self._found_for = self.cache.everything(), now
        return now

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
            self.later(now, self._found)
        else:
            self.take(now, grouped(self._found))

    def take(self, generation: int, likeness: dict[tuple[Path, int], int]) -> None:
        """The groups worked out from what was found at ``generation``; other
        faces found since: shown meanwhile, to be grouped again."""
        self._likeness, self._for = likeness, generation
        if generation == self.cache.generation:
            self.cache.keep_likeness(likeness)

    def members(self, library: Library) -> list[FaceMember]:
        """Every face of a photo of the library, with what the person said of
        it; read again when the faces found, the facts or the library change."""
        self.regroup()
        state = (self._for, self._found_for, library.engine.changes, len(library), id(library))
        if state == self._read_for:
            return self._read
        found = self._members(library, self._likeness)
        self._read, self._read_for = _proposed(found, library.people.rejected(), self.by), state
        return self._read

    def _members(self, library: Library, likeness: dict[tuple[Path, int], int]) -> list[FaceMember]:
        people = {p.id: p for p in library.people}
        named, nobody = _facts(library, people)
        alone = WAITING if self.waiting else -1
        found = []
        for path, k, face in self._found:
            element = library.get(path)
            if element is None:  # Folder closed, file gone or in the trash.
                continue
            person = next((p for p, region in named.get(element.id, ())
                           if overlap(region, face.region) >= COVERS), None)
            if person is not None:
                state = "named"
            elif any(overlap(region, face.region) >= COVERS for region in nobody.get(element.id, ())):
                state = "unidentified"
            else:
                state = "unnamed"
            found.append(FaceMember(element, k, face, state, person, likeness.get((path, k), alone)))
        return found

    def counts(self, library: Library) -> Counter:
        """Faces by state, and by person named (their identity). Never groups
        them: the action bar asks at every start, and grouping many takes seconds."""
        state = (self._look(), library.engine.changes, len(library), id(library))
        if state != self._counted_for:
            counted = Counter()
            for m in self._members(library, {}):
                counted[m.state] += 1
                if m.person is not None:
                    counted[m.person.id] += 1
            self._counted, self._counted_for = counted, state
        return self._counted

    def member(self, library: Library, key) -> FaceMember | None:
        return next((m for m in self.members(library) if m.key == key), None)

    def of_keys(self, library: Library, keys) -> list[FaceMember]:
        """The faces of these keys (the checks), in their order here."""
        keys = set(keys)
        return [m for m in self.members(library) if m.key in keys]


def _facts(library: Library, people: dict[str, Person]):
    """The regions of the links, by element: to people, and « unidentified »."""
    named: dict[str, list] = {}
    for person in people.values():
        for tag in library.people.tags(person.id):
            if tag.region is not None:
                named.setdefault(tag.element, []).append((person, tag.region))
    return named, library.people.unidentified()


def _proposed(found: list[FaceMember], rejected: dict, by: str = "faces") -> list[FaceMember]:
    """In each group of faces alike, the person most of its named faces are:
    proposed for the faces of the group not named yet, unless said not to be
    her (« Pas Lucie »: ``rejected``, by element)."""
    from dataclasses import replace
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

    def refused(m: FaceMember, person: Person) -> bool:
        return any(p == person.id and overlap(region, m.face.region) >= COVERS
                   for p, region in rejected.get(m.element.id, ()))
    return [replace(m, proposal=Proposal(m.element, best[m.likeness].id, best[m.likeness].name,
                                         round(share[m.likeness], 3), by, m.face.region))
            if m.state == "unnamed" and m.likeness in best and not refused(m, best[m.likeness]) else m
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
    and those proposed for her (« Peut-être … »)."""

    which: str = "unnamed"
    person_id: str | None = None
    label: str = "À nommer"
    container = "Subject"
    keeps_order = True  # Its own order: by group of faces alike.
    shows_faces = True
    members = True
    offers_people = True
    kind_words = ("visage", "visages")
    feminine = False

    @property
    def subject(self) -> str | None:
        """The person its line stands for (its « … » menu: core/people.PeopleStore.row_verbs)."""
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
            return _in_groups(mine, sizes) + _in_groups(maybe, sizes)
        return _in_groups([m for m in found if m.state == self.which], sizes)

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
            return (1, f"Peut-être {m.proposal.name}")
        if m.likeness == WAITING:
            return (WAITING, "Regroupement des visages en cours…")
        if m.likeness < 0:
            return (-1, "Visages vus une seule fois")
        if m.proposal is not None:
            return (m.likeness, f"Visages semblables · peut-être {m.proposal.name}")
        return (m.likeness, "Visages semblables")


def _in_groups(members: list[FaceMember], sizes: Counter) -> list[FaceMember]:
    """The largest groups of faces alike first (``sizes``: of every face
    found), then the faces alike to none; in a group, by date."""
    return sorted(members, key=lambda m: (m.likeness < 0, -sizes.get(m.likeness, 0), m.likeness,
                                          m.element.sort_key))
