"""What the person already said of her photos where they come from (a Nextcloud: her favourites,
her tags, her comments, her albums), taken up here if she likes: read there, never written there.

``Marks`` is what a medium says (``Access.marks``), by file. ``News`` is what of it the universe
does not say yet: never in place of what she said here. Favourites, comments and albums are clear:
taken up together, one step to undo. A tag is only a word: she says what it is (``Becomes``:
an album, an event, a place…), once for each. No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from .collections import Change
from .commented import COMMENTABLE
from .depicted import DEPICTIVE, Tag
from .elements import SHOT
from .happened import DATABLE
from .located import LOCATABLE
from .member import MEMBER
from .rated import RATEABLE, STARS
from .shown import PICTURING

if TYPE_CHECKING:
    from photospaces.engine.model import Verb

    from .library import Library


@dataclass(frozen=True)
class Marks:
    favorites: tuple[Path, ...] = ()
    comments: Mapping[Path, str] = field(default_factory=dict)
    albums: Mapping[str, tuple[Path, ...]] = field(default_factory=dict)  # By name, in their order.
    tags: Mapping[str, tuple[Path, ...]] = field(default_factory=dict)


def _album(library: Library, name: str):
    folded = name.strip().casefold()
    return next((a for a in library.collections.albums() if a.name.casefold() == folded), None)


class News:
    """Of ``marks``, what is not said here."""

    def __init__(self, library: Library, marks: Marks) -> None:
        self.library = library

        def said(o: str, name: str):
            return library.engine.get(o).attributes.get(name)
        self.favorites = [o for o in library.ids_of(marks.favorites) if not said(o, "rating")]
        self.comments = {o: text for path, text in marks.comments.items() for o in library.ids_of([path])
                         if text.strip() and not said(o, "comment")}
        self.albums: dict[str, list[str]] = {}
        for name, paths in marks.albums.items():
            there = _album(library, name)
            new = [o for o in library.ids_of(paths) if there is None or o not in set(there.members)]
            if new:
                self.albums[name.strip()] = new
        self.tags: dict[str, list[str]] = {}
        for name, paths in sorted(marks.tags.items(), key=lambda tag: (-len(tag[1]), tag[0].casefold())):
            objects = library.ids_of(paths)
            if objects and not any(b.known(library, name) and not b.missing(library, name, objects) for b in BECOMES):
                self.tags[name.strip()] = objects

    @property
    def clear(self) -> bool:
        """Something is taken up as it is, without a question for each."""
        return bool(self.favorites or self.comments or self.albums)

    def __bool__(self) -> bool:
        return self.clear or bool(self.tags)

    def take(self, where: str) -> Change:
        """The favourites, the comments, the albums; ``where`` they were said."""
        library = self.library
        if not self.clear:
            return Change("", None)
        with library.engine.as_one(f"Reprise de {where}", library.author) as op:
            RATEABLE.rate(library, self.favorites, STARS)
            for o, text in self.comments.items():
                COMMENTABLE.comment(library, [o], text)
            for name, objects in self.albums.items():
                there = _album(library, name)
                if there is None:
                    MEMBER.add_to_new(library, objects, name)
                else:
                    MEMBER.add(library, objects, there.id)
        return Change("", op)


class Becomes:
    """What a tag is, when the person says it."""

    label = ""

    def known(self, library: Library, name: str) -> str | None:
        """The one of that name here, if there is one."""
        raise NotImplementedError

    def _there(self, library: Library, subject: str) -> Iterable[str]:
        """What is in it, or of it."""
        raise NotImplementedError

    def missing(self, library: Library, name: str, objects: list[str]) -> list[str]:
        """Those of ``objects`` it is still to be said of."""
        subject = self.known(library, name)
        there = set(self._there(library, subject)) if subject else set()
        return [o for o in objects if o not in there]

    def likely(self, library: Library, name: str) -> bool:
        """Its name alone says it is one."""
        return self.known(library, name) is not None

    def gesture(self, library: Library, name: str, objects: list[str]) -> tuple[Verb, list, tuple]:
        """The verb that says it, of what, with what."""
        raise NotImplementedError


class AnAlbum(Becomes):
    label = "Un album"

    def known(self, library, name):
        album = _album(library, name)
        return album.id if album is not None else None

    def _there(self, library, subject):
        return library.collections.get(subject).members

    def gesture(self, library, name, objects):
        album, objects = self.known(library, name), self.missing(library, name, objects)
        return (MEMBER.add, objects, (album,)) if album else (MEMBER.add_to_new, objects, (name,))


class ASubject(Becomes):
    """One of the tab « Étiquettes »: said of photos and videos only."""

    kind = ""

    def known(self, library, name):
        subject = library.tags.get(self.kind).find(name)
        return subject.id if subject is not None else None

    def _there(self, library, subject):
        return library.tags.get(self.kind).tagged_below(subject)

    def missing(self, library, name, objects):
        shot = {e.id for e in library.elements_of(objects) if e.kind in SHOT}
        return [o for o in super().missing(library, name, objects) if o in shot]


class AnEvent(ASubject):
    label, kind = "Un événement", "events"

    def likely(self, library, name):
        return super().likely(library, name) or library.events.vocabulary.guess(name) is not None

    def gesture(self, library, name, objects):
        event, objects = self.known(library, name), self.missing(library, name, objects)
        return (DATABLE.put_in, objects, (event,)) if event else \
            (DATABLE.put_in_new, objects, (name, library.events.vocabulary.guess(name)))


class APerson(ASubject):
    label, kind = "Une personne", "people"

    def gesture(self, library, name, objects):
        return DEPICTIVE.identify_new, [Tag(o) for o in self.missing(library, name, objects)], (name,)


class APlace(ASubject):
    label, kind = "Un lieu", "places"

    def known(self, library, name):
        place = library.places.named(name)
        return place.id if place is not None else None

    def missing(self, library, name, objects):
        """One is in one place: those located here stay where they are."""
        located = library.places.located()
        return [o for o in super().missing(library, name, objects) if o not in located]

    def gesture(self, library, name, objects):
        place, objects = self.known(library, name), self.missing(library, name, objects)
        return (LOCATABLE.locate, objects, (place,)) if place else (LOCATABLE.locate_new, objects, (name,))


class AThing(ASubject):
    label, kind = "Ce qu'on y voit (chien, bateau…)", "things"

    @staticmethod
    def _category(library, name):
        """« Chien » is the category « Chiens »."""
        return library.things.named(name) or library.things.named(f"{name.strip()}s")

    def known(self, library, name):
        category = self._category(library, name)
        thing = library.things.of(category.key) if category is not None else None
        return thing.id if thing is not None else None

    def likely(self, library, name):
        return self._category(library, name) is not None

    def gesture(self, library, name, objects):
        category = self._category(library, name)
        return PICTURING.show_new, self.missing(library, name, objects), (category.name if category else name,)


BECOMES: tuple[Becomes, ...] = (AnAlbum(), AnEvent(), APerson(), APlace(), AThing())


def becomes(library: Library, name: str) -> list[Becomes]:
    """What a tag may be, the likeliest first."""
    return sorted(BECOMES, key=lambda b: (b.known(library, name) is None, not b.likely(library, name)))


__all__ = ["BECOMES", "Becomes", "Marks", "News", "becomes"]
