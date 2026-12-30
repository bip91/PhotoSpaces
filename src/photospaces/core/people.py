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

from .collections import Change
from .tags import TAGGED, TagKind
from .topics import WHO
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
    by: str | None = None  # What proposed it, if the person confirmed a proposal (provenance).


def overlap(a, b) -> float:
    """How much two regions are one (intersection over union)."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    w = max(0.0, min(ax + aw, bx + bw) - max(ax, bx))
    h = max(0.0, min(ay + ah, by + bh) - max(ay, by))
    union = aw * ah + bw * bh - w * h
    return w * h / union if union > 0 else 0.0


class PeopleStore(TagKind):
    """People: a photo is linked to a person with where the face is."""

    key = "people"
    topic = WHO
    label = "Personnes"
    role = ROLE
    root_name = ROOT

    def _subject(self, node_id: str, attributes: dict) -> Person:
        return Person(node_id, attributes.get("name", ""))

    def row_verbs(self, subject_id: str) -> list[tuple[str, str, bool]]:
        """Her line's « … »: her birth is an event (core/events), its date said here."""
        return [("born", "Date de naissance…", True), ("rename", "Renommer…", True), ("delete", "Supprimer…", True)]

    def first_source(self, recogniser):
        from .naming import FacesSource
        return FacesSource("unnamed")

    def column(self, library, recogniser) -> list:
        from .containers import tags_column
        return tags_column(library)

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
        person keeps its link, placed if it was not; another face of it
        named too has its own. One operation."""
        name = name.strip()
        person, tags = self.find(name), list(tags)
        on: dict[str, list] = {}  # What was said of the faces of these photos.
        for link in self.engine.links_from((TAGGED, UNIDENTIFIED, REJECTED), dict.fromkeys(t.element for t in tags)):
            on.setdefault(link.source, []).append(link)
        with self.engine.operation(f"Nommer « {name} »", self.author) as op:
            person_id = person.id if person else self.new_subject(name)
            known: dict[str, list] = {}  # Her links, by photo.
            for link in self.engine.links(TAGGED, target=person_id):
                known.setdefault(link.source, []).append((link.id, _region(link.attributes)))
            for tag in tags:
                if tag.region is not None:  # What covered this face goes: it is her now.
                    self._uncover(tag, person_id, on.get(tag.element, ()))
                hers = known.setdefault(tag.element, [])
                if hers and (tag.region is None or any(r and overlap(r, tag.region) >= 0.4 for _, r in hers)):
                    continue
                carried = {"region": list(tag.region) if tag.region else None, "by": tag.by}
                carried = {k: v for k, v in carried.items() if v is not None}
                unplaced = next((i for i, (_, r) in enumerate(hers) if r is None), None)
                if unplaced is not None:  # Said to be on the photo: now one knows where.
                    self.engine.update_link(hers[unplaced][0], carried)
                    hers[unplaced] = (hers[unplaced][0], tag.region)
                else:
                    hers.append((self.engine.link(TAGGED, tag.element, person_id, carried or None), tag.region))
        return Change(person_id, op)

    def delete(self, person_id: str) -> Change:
        """The name only (a mistake, someone named twice): her photos are untouched,
        her faces are to name again. One operation."""
        person, engine = self.get(person_id), self.engine
        if person is None:
            return Change(person_id, None)
        with engine.operation(f"Supprimer « {person.name} »", self.author) as op:
            for nature in engine.schema.links:  # Whatever is said of her: faces, her cameras, events.
                for link in engine.links(nature, target=person_id) + engine.links(nature, source=person_id):
                    engine.unlink(link.id)
            engine.delete(person_id)
        return Change(person_id, op)

    def _uncover(self, tag: Tag, person_id: str, links: Iterable) -> None:
        """Before naming a face: of its photo's ``links``, another person's on
        it (a mistake put right), « non identifié », « pas elle » for this person."""
        for link in links:
            region = _region(link.attributes)
            if region is None or overlap(region, tag.region) < 0.4:
                continue
            if (link.nature == TAGGED and link.target == person_id) or (
                    link.nature == REJECTED and link.target != person_id):
                continue
            self.engine.unlink(link.id)

    def said_on(self, elements: Iterable[str]) -> dict[str, list[tuple[str, str, tuple]]]:
        """What the person said of the faces of these photos, by photo: (the
        link's nature: named, not identified, not her; the person, or the node; the region)."""
        found: dict[str, list] = {}
        for link in self.engine.links_from((TAGGED, UNIDENTIFIED, REJECTED), elements):
            region = _region(link.attributes)
            if region is not None:
                found.setdefault(link.source, []).append((link.nature, link.target, region))
        return found

    def leave_unidentified(self, tags: Iterable[Tag]) -> Change:
        """These faces are nobody to name: they are not asked about again. One operation."""
        tags = [t for t in tags if t.region is not None]
        if not tags:
            return Change(None, None)
        with self.engine.operation(f"Non identifiés ({len(tags)})", self.author) as op:
            root = self.made_root()
            for tag in tags:
                self.engine.link(UNIDENTIFIED, tag.element, root, {"region": list(tag.region)})
        return Change(root, op)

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
