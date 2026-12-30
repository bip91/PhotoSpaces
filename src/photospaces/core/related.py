"""Relations to a subject (docs/05): Marie, Cancale, « Noël 2024 » are objects
of their own, with their attributes; a photo, a letter, an event are linked
to them. A tag is such a link, not a value: the subject renamed, all that is
linked to it follows.

Two traits for each relation:

- ``Relatable``, by the type: it may be related (any photo can be located).
  One says it, confirms what is proposed, denies it.
- ``Related``, by the link: it is (only a photo located carries it, grafted
  by the role of the subject's node). One takes it back, one filters on it.

A relation derives from both and tells only what is its own. Neither supposes
a photo: what may be related is what its type says, below « Object ».

No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from photospaces.engine import Field, Link, Trait
from photospaces.engine.model import verb

from .collections import Change
from .proposals import Proposal
from .tags import REJECTED, TAGGED, TagKind

if TYPE_CHECKING:
    from .library import Library

NOTHING = Change("", None)


class Related(Trait):
    """Linked to subjects of one kind (core/tags.TagKind, by its key)."""

    def __init__(self, name: str, kind: str, fields: tuple[Field, ...] = ()) -> None:
        super().__init__(name, fields)
        object.__setattr__(self, "kind", kind)  # Frozen, as every declaration.

    def subjects(self, library: Library) -> TagKind:
        return library.tags.get(self.kind)

    def links(self, library: Library, objects: Iterable[str]) -> dict[str, list[Link]]:
        """The links of each of these objects to a subject of the kind (those that have one)."""
        subjects, found = self.subjects(library), {}
        for link in library.engine.links_from((TAGGED,), objects):
            if subjects.get(link.target) is not None:
                found.setdefault(link.source, []).append(link)
        return found

    def replaced(self, links: list[Link]) -> list[Link]:
        """The links that go when the object is related to another subject: none,
        it may be to several."""
        return []

    # -- in an operation: what the verbs, here and of ``Relatable``, are made of ------------

    def relate(self, library: Library, objects: Iterable[str], subject: str, by: str | None = None) -> None:
        """Each of these linked to the subject (those that are stay so); ``by``: what proposed it."""
        objects = list(objects)
        links = self.links(library, objects)
        for o in objects:
            there = links.get(o, [])
            if any(link.target == subject for link in there):
                continue
            self.unlink(library, self.replaced(there))
            library.engine.link(TAGGED, o, subject, {"by": by} if by else None)

    def unlink(self, library: Library, links: Iterable[Link]) -> None:
        for link in links:
            library.engine.unlink(link.id)

    # -- verbs ------------------------------------------------------------------------------

    @verb("Retirer")
    def remove(self, library: Library, objects: list[str]) -> Change:
        """No longer related: what was said is taken back, and may be proposed again."""
        links = [link for there in self.links(library, objects).values() for link in there]
        if not links:
            return NOTHING
        with library.engine.operation(f"Retirer : {self.names(library, (link.target for link in links))}",
                                      library.author) as op:
            self.unlink(library, links)
        return Change("", op)

    def names(self, library: Library, subjects: Iterable[str]) -> str:
        kind = self.subjects(library)
        return ", ".join(kind.get(s).name for s in dict.fromkeys(subjects))

    def carried(self, engine, objects: Iterable[str]) -> list[str]:
        """Any object: carried by the link, that the verbs read themselves."""
        return list(dict.fromkeys(objects))


class Relatable(Trait):
    """May be related, by ``relation``: the trait it gets then."""

    def __init__(self, name: str, relation: Related, fields: tuple[Field, ...] = ()) -> None:
        super().__init__(name, fields)
        object.__setattr__(self, "relation", relation)

    def proposals(self, library: Library) -> dict[str, Proposal]:
        """What is proposed to the objects not related yet (core/proposals), by object:
        worked out here, kept by the subjects' kind (``TagKind.proposals``)."""
        return {}

    def _proposed(self, library: Library, objects: Iterable[str]) -> dict[str, Proposal]:
        proposed = self.relation.subjects(library).proposals(library)
        return {o: proposed[o] for o in objects if o in proposed}

    @verb("C'est bien cela")
    def confirm(self, library: Library, objects: list[str]) -> Change:
        """Each to the subject proposed to it, what proposed it kept on the link."""
        proposed = self._proposed(library, objects)
        if not proposed:
            return NOTHING
        together: dict[tuple[str, str], list[str]] = {}
        for o, p in proposed.items():
            together.setdefault((p.subject, p.by), []).append(o)
        names = self.relation.names(library, (subject for subject, _ in together))
        with library.engine.operation(f"{self.said} : {names}", library.author) as op:
            for (subject, by), them in together.items():
                self.relation.relate(library, them, subject, by)
        return Change(next(iter(together))[0], op)

    @verb("Pas cela")
    def deny(self, library: Library, objects: list[str]) -> Change:
        """What was said is taken back; what was only proposed is refused, never proposed again."""
        links = self.relation.links(library, objects)
        refused = self._proposed(library, (o for o in objects if o not in links))
        if not links and not refused:
            return NOTHING
        with library.engine.operation(self.denied, library.author) as op:
            for there in links.values():
                self.relation.unlink(library, there)
            for o, p in refused.items():
                library.engine.link(REJECTED, o, p.subject)
        return Change("", op)

    # What the journal calls them.
    said = "C'est bien cela"
    denied = "Pas cela"
