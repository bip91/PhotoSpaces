"""What one sees on it: the traits ``Picturing`` (any photo or video) and
``Shows`` (once said). The categories themselves, their tree, are core/things.

A category is said by its key in the vocabulary (core/categories): its node
is made in the universe at the first photo said to show it. A photo may show
several, so several may be proposed to it: ``confirm`` and ``deny`` take the
likeliest, unless ``named`` tells which.

No Qt.
"""

from __future__ import annotations

from collections.abc import Generator, Iterable, Mapping
from typing import TYPE_CHECKING

from photospaces.engine import Field
from photospaces.engine.model import verb

from .ahead import whole
from .collections import Change
from .parameters import AName, ASubject
from .proposals import Proposal
from .related import Relatable, Related

if TYPE_CHECKING:
    from .library import Library


STEP = 500  # So many photos at a time (``Picturing.sighting``).


class Shows(Related):
    """Several categories, each of them of its parents too."""

    def __init__(self) -> None:
        super().__init__("Shows", "things", (
            Field("things", "list", data="thing", label="Objet", stored=False,  # Read from the links.
                  words=("objet", "objets", "quoi", "scene", "paysage")),))


class Picturing(Relatable):
    """May show things: a photo, a video; not a document."""

    def __init__(self) -> None:
        super().__init__("Picturing", SHOWS)

    @verb("C'est", ASubject("category", "une catégorie", "things"))
    def show(self, library: Library, objects: list[str], category: str) -> Change:
        """A category, by its key; proposed to all of these, it is confirmed: what proposed it is kept."""
        things = library.things
        sighted = self.sighted(library, objects)
        if objects and all(any(p.subject == category for p in sighted.get(o, ())) for o in objects):
            return self.confirm(library, objects, dict.fromkeys(objects, category))
        known = things.of(category)
        if known is not None:
            return self._related(library, objects, known.id)
        return self._related_to_made(library, objects, things.name_of(category), lambda: things.made(category))

    @verb("Nouvelle catégorie", AName("name", "le nom de la catégorie"))
    def show_new(self, library: Library, objects: list[str], name: str, parent: str = "") -> Change:
        """A category of the person's own, made under ``parent`` (its key), else at the top;
        one of that name already there: that one."""
        things = library.things
        known = things.named(name)
        if known is not None:
            return self.show(library, objects, known.key)
        return self._related_to_made(library, objects, name, lambda: things.made_new(name, parent))

    # -- what is proposed: by the recogniser of its kind (core/objects), the person's word taken --

    def sighted(self, library: Library, objects: Iterable[str] | None = None) -> dict[str, list[Proposal]]:
        return whole(self.sighting(library, objects))

    def sighting(self, library: Library, objects: Iterable[str] | None = None,
                 ) -> Generator[None, None, dict[str, list[Proposal]]]:
        """All that is proposed to these (None: to every photo looked at), in steps: the
        likeliest first: nothing under a category refused, nothing above or at
        one confirmed (something finer may be); of what is left, the finest."""
        things = library.things
        if things.recogniser is None:
            return {}
        likely, by = (yield from things.recogniser.proposing()), things.recogniser.provenance
        looked_at = map(library.get, likely) if objects is None else \
            (e for e in library.files_of(list(objects)) if e.path in likely)  # Any file of the photo.
        categories, (confirmed, refused) = things.categories, things.said()
        found: dict[str, list[Proposal]] = {}
        for n, e in enumerate(looked_at):
            if n % STEP == STEP - 1:
                yield
            if e is None or e.id in found:  # Another file of the same photo.
                continue
            no = set().union(*(categories.below(k) for k in refused.get(e.id, ())))
            for k in confirmed.get(e.id, ()):
                no |= {k} | categories.ancestors(k)
            score = {k: v for k, v in likely[e.path] if k not in no}
            # By the recogniser's tree first: it counts a dog as an animal, wherever the person put dogs.
            finest = categories.finest(things.shipped.finest(sorted(score, key=lambda k: -score[k])))
            found[e.id] = [Proposal(e, k, categories.get(k).name, score[k], by) for k in finest]
        return {e: made for e, made in found.items() if made}

    def proposals(self, library: Library) -> dict[str, Proposal]:
        return {e: made[0] for e, made in library.things.sighted(library).items()}

    def _proposed(self, library: Library, objects: Iterable[str],
                  named: Mapping[str, str] | None = None) -> dict[str, Proposal]:
        named, found = named or {}, {}
        for o, made in self.sighted(library, objects).items():
            p = next((p for p in made if p.subject == named.get(o, p.subject)), None)
            if p is not None:
                found[o] = p
        return found

    def _denied(self, library: Library, objects: Iterable[str],
                named: Mapping[str, str] | None = None) -> dict[str, Proposal]:
        """A category named is denied, proposed or not (said by mistake)."""
        objects, name_of = list(objects), library.things.name_of
        return {**self._proposed(library, objects, named),
                **{o: Proposal(None, named[o], name_of(named[o]), 1.0, "") for o in objects if o in (named or {})}}

    def subject_confirmed(self, library: Library, proposal: Proposal) -> str:
        return library.things.made(proposal.subject)

    def subject_denied(self, library: Library, proposal: Proposal) -> str:
        return library.things.made(proposal.subject)


SHOWS = Shows()
PICTURING = Picturing()
