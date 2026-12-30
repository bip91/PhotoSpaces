"""The people of the photos (docs/05: the subjects tree, role « Personne »):
facts of the universe, the person's work. A person is a subject under
« Personnes », the node that carries the role (its children get the trait
Person, the photos linked to them the trait Depicts). A photo is linked to
a person by « tagged », the link carrying what belongs to the pair: where
the face is (``region``: x, y, width, height in parts of the upright
photo, as MWG Regions will write it in the XMP).

Faces found by the analysis (core/faces.py) are only a computation: they
become facts when the person names them, by the photo's trait
(core/depicted). Each change is one operation, undone by ``engine.undo``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from .collections import Change
from .depicted import DEPICTIVE, UNIDENTIFIED, Region, Tag, region_of
from .tags import REJECTED, TAGGED, Subject, TagKind
from .topics import WHO

ROLE = "Personne"
ROOT = "Personnes"


@dataclass(frozen=True)
class Person(Subject):
    """Someone: her photos are linked to her (core/depicted), her birth is an event (core/events)."""


class PeopleStore(TagKind):
    """People: a photo is linked to a person with where the face is."""

    key = "people"
    topic = WHO
    relatable = DEPICTIVE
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
        return [Tag(link.source, region_of(link))
                for link in self.engine.links(TAGGED, target=person_id)]

    def on(self, element_id: str) -> list[tuple[Person, Tag]]:
        """Who is on a photo, and where."""
        found = []
        for link in self.engine.links(TAGGED, source=element_id):
            person = self.get(link.target)
            if person is not None:
                found.append((person, Tag(element_id, region_of(link))))
        return found

    def made(self, name: str) -> str:
        """The person of that name, or a new one (in the operation)."""
        known = self.find(name)
        return known.id if known is not None else self.new_subject(name.strip())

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

    def said_on(self, elements: Iterable[str]) -> dict[str, list[tuple[str, str, Region]]]:
        """What the person said of the faces of these photos, by photo: (the
        link's nature: named, not identified, not her; the person, or the node; the region)."""
        found: dict[str, list] = {}
        for link in self.engine.links_from((TAGGED, UNIDENTIFIED, REJECTED), elements):
            region = region_of(link)
            if region is not None:
                found.setdefault(link.source, []).append((link.nature, link.target, region))
        return found
