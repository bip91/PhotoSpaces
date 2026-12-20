"""The people of the photos (docs/05: the subjects tree, role « Personne »):
facts of the universe, the person's work. A person is a subject under
« Personnes », the node that carries the role (its children get the trait
Person, the photos linked to them the trait Depicts). A photo is linked to
a person by « tagged », the link carrying what belongs to the pair: where
the face is (``region``: x, y, width, height in parts of the upright
photo, as MWG Regions will write it in the XMP).

Faces found by the analysis (core/faces.py) are only a computation: they
become facts here, when the person names them. Each change is one
operation, undone by ``engine.undo``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from photospaces.engine import Engine, current_author
from photospaces.engine.engine import HOLDS

from .collections import Change

TAGGED = "tagged"
# « Non identifié » (decided 2026-12-20): a face the person does not want to
# name, a stranger in the background. A link from the photo to the node
# « Personnes », with the face's region: the person's work, so in the
# universe; not « tagged », so the photo does not depict anyone by it.
UNIDENTIFIED = "unidentified"
# « Pas Lucie » (decided 2026-12-20): this face is not the person. A link
# from the photo to the person, with the face's region; not « tagged », so
# the photo does not depict her by it. Recognition proposes her there no more.
REJECTED = "rejected"
ROLE = "Personne"
ROOT = "Personnes"


@dataclass(frozen=True)
class Person:
    id: str
    name: str


@dataclass(frozen=True)
class Tag:
    """A photo of a person: the element, and where the face is (None: on
    the photo, not placed)."""

    element: str
    region: tuple[float, float, float, float] | None = None


def overlap(a, b) -> float:
    """How much two regions are one (intersection over union)."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    w = max(0.0, min(ax + aw, bx + bw) - max(ax, bx))
    h = max(0.0, min(ay + ah, by + bh) - max(ay, by))
    union = aw * ah + bw * bh - w * h
    return w * h / union if union > 0 else 0.0


class SubjectStore:
    """The subjects under one node of the tree that carries a role (« Personnes »,
    « Objets »), and the photos linked to them by « tagged »: facts of the
    universe, one operation each. A kind of subject derives from it."""

    role = ""  # The role of the node (engine/photos.py).
    root_name = ""

    def __init__(self, engine: Engine, author: str | None = None) -> None:
        self.engine = engine
        self.author = author or current_author()

    def root(self) -> str | None:
        """The node that carries the role, if there is one yet."""
        for node_id, node in self.engine.subjects.items():
            if node.parent is None and self.role in node.attributes.get("roles", []):
                return node_id
        return None

    def _root(self) -> str:
        """The node, made at the first subject (in the operation)."""
        root = self.root()
        if root is None:  # Held by the space: the column lists its subjects (core/containers).
            root = self.engine.create("Subject", {"name": self.root_name, "roles": [self.role]})
            self.engine.link(HOLDS, self.engine.space, root)
        return root

    def _subject(self, node_id: str, attributes: dict):
        return Person(node_id, attributes.get("name", ""))

    def __iter__(self):
        root = self.root()
        if root is None:
            return iter(())
        found = [self._subject(n, self.engine.subjects[n].attributes)
                 for n in self.engine.descendants(root) if n != root]
        return iter(sorted(found, key=lambda p: p.name.casefold()))

    def get(self, subject_id: str):
        return next((p for p in self if p.id == subject_id), None)

    def find(self, name: str):
        folded = name.strip().casefold()
        return next((p for p in self if p.name.casefold() == folded), None)

    def _new(self, name: str, attributes: dict | None = None) -> str:
        """A subject under the node (in an operation)."""
        return self.engine.create("Subject", {"name": name, **(attributes or {})}, parent=self._root())

    def tagged(self, subject_id: str) -> list[str]:
        """The elements linked to the subject."""
        return [link.source for link in self.engine.links(TAGGED, target=subject_id)]

    def untag(self, subject_id: str, elements: Iterable[str]) -> Change:
        """These photos no longer show the subject."""
        wanted = set(elements)
        links = [link.id for link in self.engine.links(TAGGED, target=subject_id) if link.source in wanted]
        if not links:
            return Change(subject_id, None)
        with self.engine.operation(f"Retirer « {self.get(subject_id).name} »", self.author) as op:
            for link in links:
                self.engine.unlink(link)
        return Change(subject_id, op)

    def rename(self, subject_id: str, name: str) -> Change:
        obj = self.engine.get(subject_id)
        name = name.strip()
        if obj.attributes.get("name") == name:
            return Change(subject_id, None)
        with self.engine.operation(f"Renommer « {name} »", self.author) as op:
            self.engine.update(subject_id, {"name": name}, expected_rev=obj.rev)
        return Change(subject_id, op)


class PeopleStore(SubjectStore):
    """People: a photo is linked to a person with where the face is."""

    role = ROLE
    root_name = ROOT

    def tags(self, person_id: str) -> list[Tag]:
        return [Tag(link.source, _region(link.attributes))
                for link in self.engine.links(TAGGED, target=person_id)]

    def on(self, element_id: str) -> list[tuple[Person, Tag]]:
        """Who is on a photo, and where."""
        found = []
        for link in self.engine.links(TAGGED, source=element_id):
            person = self.get(link.target)
            if person is not None:
                found.append((person, Tag(element_id, _region(link.attributes))))
        return found

    def name(self, name: str, tags: Iterable[Tag]) -> Change:
        """These faces are ``name``: a new person (taguer crée l'instance,
        docs/05), or one already named. A photo already linked to the
        person keeps its link. One operation."""
        name = name.strip()
        person = self.find(name)
        with self.engine.operation(f"Nommer « {name} »", self.author) as op:
            person_id = person.id if person else self._new(name)
            known = {link.source for link in self.engine.links(TAGGED, target=person_id)}
            for tag in tags:
                if tag.region is not None:  # What covered this face goes: it is her now.
                    self._uncover(tag, person_id)
                if tag.element in known:
                    continue
                known.add(tag.element)
                self.engine.link(TAGGED, tag.element, person_id,
                                 {"region": list(tag.region)} if tag.region else None)
        return Change(person_id, op)

    def _uncover(self, tag: Tag, person_id: str) -> None:
        """Before naming a face: another person's link on it (a mistake put
        right), « non identifié », « pas elle » for this person."""
        for nature in (TAGGED, UNIDENTIFIED, REJECTED):
            for link in self.engine.links(nature, source=tag.element):
                region = _region(link.attributes)
                if region is None or overlap(region, tag.region) < 0.4:
                    continue
                if (nature == TAGGED and link.target == person_id) or (
                        nature == REJECTED and link.target != person_id):
                    continue
                self.engine.unlink(link.id)

    def unidentified(self) -> dict[str, list[tuple[float, float, float, float]]]:
        """The faces said « non identifié »: their regions, by element."""
        root = self.root()
        found: dict[str, list] = {}
        if root is None:
            return found
        for link in self.engine.links(UNIDENTIFIED, target=root):
            region = _region(link.attributes)
            if region is not None:
                found.setdefault(link.source, []).append(region)
        return found

    def leave_unidentified(self, tags: Iterable[Tag]) -> Change:
        """These faces are nobody to name: they are not asked about again. One operation."""
        tags = [t for t in tags if t.region is not None]
        if not tags:
            return Change(None, None)
        with self.engine.operation(f"Non identifiés ({len(tags)})", self.author) as op:
            root = self._root()
            for tag in tags:
                self.engine.link(UNIDENTIFIED, tag.element, root, {"region": list(tag.region)})
        return Change(root, op)

    def rejected(self) -> dict[str, list[tuple[str, tuple[float, float, float, float]]]]:
        """The faces said not to be someone: (person, region), by element."""
        found: dict[str, list] = {}
        for person in self:
            for link in self.engine.links(REJECTED, target=person.id):
                region = _region(link.attributes)
                if region is not None:
                    found.setdefault(link.source, []).append((person.id, region))
        return found

    def not_person(self, person_id: str, tags: Iterable[Tag]) -> Change:
        """« Pas Lucie »: these faces are not her. Her links that cover them go,
        and each face keeps that it is not her. One operation."""
        tags = [t for t in tags if t.region is not None]
        if not tags:
            return Change(person_id, None)
        person = self.get(person_id)
        with self.engine.operation(f"Pas « {person.name if person else ''} »", self.author) as op:
            for tag in tags:
                for link in self.engine.links(TAGGED, source=tag.element, target=person_id):
                    region = _region(link.attributes)
                    if region is None or overlap(region, tag.region) >= 0.4:
                        self.engine.unlink(link.id)
                self.engine.link(REJECTED, tag.element, person_id, {"region": list(tag.region)})
        return Change(person_id, op)


def _region(attributes: dict | None):
    region = (attributes or {}).get("region")
    return tuple(region) if region else None
