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

from collections.abc import Callable, Iterable, Mapping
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
        """The links that another subject said, or this one denied, takes back:
        none, an object may be related to several."""
        return []

    def links_within(self, library: Library, objects: Iterable[str], subject: str) -> list[Link]:
        """Their links to the subject, or to one under it."""
        inside = self.subjects(library).below(subject)
        return [link for there in self.links(library, objects).values() for link in there if link.target in inside]

    # -- in an operation: what the verbs, here and of ``Relatable``, are made of ------------

    def relate(self, library: Library, objects: Iterable[str], subject: str, by: str | None = None) -> None:
        """Each of these linked to the subject (those that are stay so); ``by``: what proposed it."""
        objects = list(objects)
        links = self.links(library, objects)
        self.unlink(library, self.refusals(library, objects, subject))  # The last word is the right one.
        for o in objects:
            there = links.get(o, [])
            if any(link.target == subject for link in there):
                continue
            self.unlink(library, self.replaced(there))
            library.engine.link(TAGGED, o, subject, {"by": by} if by else None)

    def unlink(self, library: Library, links: Iterable[Link]) -> None:
        for link in links:
            library.engine.unlink(link.id)

    def refusals(self, library: Library, objects: Iterable[str], subject: str) -> list[Link]:
        """The links by which some of these refuse the subject."""
        return [link for link in library.engine.links_from((REJECTED,), objects) if link.target == subject]

    def refuse(self, library: Library, objects: Iterable[str], subject: str) -> None:
        """Not related to the subject: what said so is taken back, never proposed to them again."""
        objects = list(objects)
        self.unlink(library, (link for there in self.links(library, objects).values() for link in there
                              if link.target == subject))
        refused = {link.source for link in self.refusals(library, objects, subject)}
        for o in objects:
            if o not in refused:
                library.engine.link(REJECTED, o, subject)

    # -- verbs ------------------------------------------------------------------------------

    @verb("Retirer")
    def remove(self, library: Library, objects: list[str], subject: str | None = None) -> Change:
        """No longer related (to ``subject`` and those under it, else to any):
        what was said is taken back, and may be proposed again."""
        links = self.links_within(library, objects, subject) if subject else \
            [link for there in self.links(library, objects).values() for link in there]
        if not links:
            return NOTHING
        names = self.names(library, [subject] if subject else (link.target for link in links))
        with library.engine.operation(f"Retirer : {names}", library.author) as op:
            self.unlink(library, links)
        return Change(subject or "", op)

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

    @property
    def kind(self) -> str:
        return self.relation.kind

    # What the journal calls them.
    saying = "C'est"
    said = "C'est bien cela"
    denied = "Pas cela"

    # -- what the verbs of a relation that say it are made of ---------------------------------

    def _related(self, library: Library, objects: list[str], subject: str) -> Change:
        """All related to a subject known, in one operation (none if they are already)."""
        links = self.relation.links(library, objects)
        if all(any(link.target == subject for link in links.get(o, ())) for o in objects):
            return Change(subject, None)
        return self._related_to_made(library, objects, self.relation.names(library, [subject]), lambda: subject)

    def _related_to_made(self, library: Library, objects: list[str], name: str, made: Callable[[], str],
                         by: str | None = None) -> Change:
        """All related to the subject that ``made`` gives, in the same operation."""
        if not objects:
            return NOTHING
        with library.engine.operation(f"{self.saying} : {name.strip()}", library.author) as op:
            subject = made()
            self.relation.relate(library, objects, subject, by)
        return Change(subject, op)

    # -- what is proposed ---------------------------------------------------------------------

    def proposals(self, library: Library) -> dict[str, Proposal]:
        """What is proposed to the objects (core/proposals), by object: worked
        out here, kept by the subjects' kind (``TagKind.proposals``)."""
        return {}

    def subject_confirmed(self, library: Library, proposal: Proposal) -> str:
        """The subject a proposal confirmed relates to (in the operation: it may be to make)."""
        return proposal.subject

    def subject_denied(self, library: Library, proposal: Proposal) -> str:
        """The subject never proposed again (in the operation)."""
        return proposal.subject

    def _proposed(self, library: Library, objects: Iterable[str],
                  named: Mapping[str, str] | None = None) -> dict[str, Proposal]:
        """What is proposed to each of these; ``named``: which one, by object, where several may be."""
        proposed = self.relation.subjects(library).proposals(library)
        return {o: proposed[o] for o in objects if o in proposed}

    def _denied(self, library: Library, objects: Iterable[str],
                named: Mapping[str, str] | None = None) -> dict[str, Proposal]:
        """What « Pas cela » refuses: what is proposed."""
        return self._proposed(library, objects, named)

    @staticmethod
    def _together(proposed: dict[str, Proposal]) -> dict[tuple, list[tuple[str, Proposal]]]:
        """The objects to which the same rule proposes the same subject."""
        found: dict[tuple, list[tuple[str, Proposal]]] = {}
        for o, p in proposed.items():
            found.setdefault((p.subject, p.name, p.by), []).append((o, p))
        return found

    @verb("C'est bien cela")
    def confirm(self, library: Library, objects: list[str], named: Mapping[str, str] | None = None) -> Change:
        """Each to the subject proposed to it, what proposed it kept on the link."""
        together = self._together(self._proposed(library, objects, named))
        if not together:
            return NOTHING
        names, first = ", ".join(dict.fromkeys(name for _, name, _ in together)), ""
        with library.engine.operation(f"{self.said} : {names}", library.author) as op:
            for (_, _, by), them in together.items():
                subject = self.subject_confirmed(library, them[0][1])
                self.relation.relate(library, [o for o, _ in them], subject, by)
                first = first or subject
        return Change(first, op)

    @verb("Pas cela")
    def deny(self, library: Library, objects: list[str], named: Mapping[str, str] | None = None) -> Change:
        """What is proposed is refused, never proposed again; what was said is
        taken back where only one subject may be (``Related.replaced``)."""
        denied = self._denied(library, objects, named)
        links = [link for there in self.relation.links(library, objects).values()
                 for link in self.relation.replaced(there)]
        if not links and not denied:
            return NOTHING
        with library.engine.operation(self.denied, library.author) as op:
            self.relation.unlink(library, links)
            for them in self._together(denied).values():
                self.relation.refuse(library, [o for o, _ in them], self.subject_denied(library, them[0][1]))
        return Change("", op)
