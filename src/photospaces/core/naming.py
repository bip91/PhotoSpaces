"""Faces to name (docs/01 lot 4): what the analysis found (core/faces.py, a
computation) put against what the person has named (core/people.py, facts).

A face is named when a tag of its photo covers it (``people.overlap``);
the others are grouped by likeness (``faces.groups``), largest first, and
each group says which person already named it looks like, if any: the
name the card proposes. No Qt; numpy only to group.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .faces import GROUP, Face, groups, signatures
from .people import Person, Tag, overlap

COVERS = 0.4  # A tag covers a face when they are this much one (intersection over union).


@dataclass(frozen=True)
class FoundFace:
    """A face of a photo, as the analysis found it: the photo, its number
    there (``k``), the face."""

    path: Path
    k: int
    face: Face

    @property
    def key(self) -> tuple[Path, int]:
        return self.path, self.k


@dataclass(frozen=True)
class FaceGroup:
    faces: tuple[FoundFace, ...]
    suggestion: Person | None = None  # Who it looks like among those named.
    # The faces seen once and like no one named, gathered at the end: the
    # card shows them together, for « Non identifiés » or to pick one out.
    alone: bool = False


def sort_out(found: Iterable[tuple[Path, int, Face]], library) -> tuple[list[FoundFace], dict[str, list[FoundFace]]]:
    """The faces of the photos in the library: those not named yet, and
    those named, by person (identity). The faces left « non identifié »
    are neither."""
    people, unnamed, named = library.people, [], {}
    nobody = people.unidentified()
    for path, k, face in found:
        element = library.get(path)
        if element is None:  # Folder closed, file gone or in the trash.
            continue
        if any(overlap(region, face.region) >= COVERS for region in nobody.get(element.id, ())):
            continue
        found_face = FoundFace(path, k, face)
        person = next((p for p, tag in people.on(element.id)
                       if tag.region is not None and overlap(tag.region, face.region) >= COVERS), None)
        if person is None:
            unnamed.append(found_face)
        else:
            named.setdefault(person.id, []).append(found_face)
    return unnamed, named


def to_name(found: Iterable[tuple[Path, int, Face]], library,
            put_aside: frozenset[tuple[Path, int]] = frozenset()) -> list[FaceGroup]:
    """The faces to name, in groups that look like one person, largest
    first; ``put_aside``: faces the person said were not of their group
    (by key), left out until the next time."""
    unnamed, named = sort_out(found, library)
    unnamed = [f for f in unnamed if f.key not in put_aside]
    if not unnamed:
        return []
    found_groups = groups([f.face for f in unnamed], [f.path for f in unnamed])
    people = {p.id: p for p in library.people}
    known = [(people[i], signatures([f.face for f in faces])) for i, faces in named.items() if i in people]
    result, alone = [], []
    for members in found_groups:
        faces = tuple(unnamed[i] for i in members)
        suggestion = _looks_like(faces, known)
        if len(faces) == 1 and suggestion is None:
            alone.extend(faces)
        else:
            result.append(FaceGroup(faces, suggestion))
    if alone:
        result.append(FaceGroup(tuple(alone), None, alone=True))
    return result


def _looks_like(faces: tuple[FoundFace, ...], known) -> Person | None:
    """The person named whose faces are, on average, alike enough to these."""
    if not known:
        return None
    mine = signatures([f.face for f in faces])
    best, best_score = None, GROUP
    for person, theirs in known:
        score = float((mine @ theirs.T).mean())
        if score >= best_score:
            best, best_score = person, score
    return best


def tags(group: Iterable[FoundFace], library) -> list[Tag]:
    """The tags that name these faces (the element of each photo, the region)."""
    found = []
    for f in group:
        element = library.get(f.path)
        if element is not None:
            found.append(Tag(element.id, f.face.region))
    return found
