"""Views: a source plus a filter.

A view shows the content of its source; an element leaves a view only when
it stops belonging to that source.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from operator import attrgetter
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from .elements import Element
from .paths import folder_within
from .search import FolderCriterion, Query

if TYPE_CHECKING:
    from .library import Library


class Source(Protocol):
    """What a container gives: its members now. ``key`` names it in the
    left column."""

    label: str

    @property
    def key(self) -> str: ...

    def elements(self, library: Library) -> Iterable[Element]: ...

    # What the interface asks a view, answered by its source (``BaseSource``).
    in_trash: bool
    collection_id: str | None
    person_id: str | None

    def shows(self, library: Library) -> str: ...
    def follows_marks(self, library: Library) -> bool: ...
    def attributes(self, library: Library) -> frozenset[str]: ...
    def tag(self, library: Library) -> str | None: ...
    def empty_text(self, library: Library) -> str: ...
    def as_rule(self, library: Library, query: Query) -> tuple[str, Query] | None: ...


class BaseSource:
    """What a source says of itself, so the interface never asks its type:
    the defaults; each source changes what differs."""

    in_trash = False  # Its elements are in the trash.
    of_library = False  # It gives elements of the library itself: sorted by their rank.
    collection_id: str | None = None  # The collection it shows, if any.
    person_id: str | None = None  # The person whose photos it shows, if any.
    keeps_order = False  # Its members come in their own order (by group), not by date.
    shows_faces = False  # Its members are faces (core/naming), not photos.
    members = False  # Its members are not photos (faces, cameras): checked and found their own way.
    offers_people = False  # Its verbs choose among the people (faces: « Nommer »).
    kind_words = ("photo", "photos")  # What its members are called.
    feminine = True  # « cochées » or « cochés ».
    container = "Everything"  # The type of the container it shows (engine/photos.py).
    by_episodes = True  # Its photos can show a cell per episode (the mosaic; not the trash).
    # What it shows of each kind of tag, if it shows one (its own sources say).
    event = None  # An event's id (core/events.EventsSource).
    place = None  # A place's id (core/places.PlacesSource).
    thing = None  # A category's key (core/things.ThingsSource).

    @property
    def subject(self) -> str | None:
        """The subject its line stands for (a person, a place, an event: its « … »
        menu, TagKind.row_verbs); None: none."""
        return None

    def proposed_of(self, member) -> str | None:
        """The category a member is shown under (ThingsSource); None: none."""
        return None

    def band_verbs(self, members: list) -> list:
        """What can be said of a whole band of these members from its header
        (« C'est Lucie » on « Peut-être Lucie »): core/actions.Invocation, each
        with its words."""
        return []

    def shows(self, library: Library) -> str: ...
    def follows_marks(self, library: Library) -> bool: ...
    def attributes(self, library: Library) -> frozenset[str]: ...
    def tag(self, library: Library) -> str | None: ...
    def empty_text(self, library: Library) -> str: ...
    def as_rule(self, library: Library, query: Query) -> tuple[str, Query] | None: ...


class BaseSource:
    """What a source says of itself, so the interface never asks its type:
    the defaults; each source changes what differs."""

    in_trash = False  # Its elements are in the trash.
    of_library = False  # It gives elements of the library itself: sorted by their rank.
    collection_id: str | None = None  # The collection it shows, if any.
    person_id: str | None = None  # The person whose photos it shows, if any.
    keeps_order = False  # Its members come in their own order (by group), not by date.
    shows_faces = False  # Its members are faces (core/naming), not photos.
    members = False  # Its members are not photos (faces, cameras): checked and found their own way.
    offers_people = False  # Its verbs choose among the people (faces: « Nommer »).
    kind_words = ("photo", "photos")  # What its members are called.
    feminine = True  # « cochées » or « cochés ».
    container = "Everything"  # The type of the container it shows (engine/photos.py).
    by_episodes = True  # Its photos can show a cell per episode (the mosaic; not the trash).
    # What it shows of each kind of tag, if it shows one (its own sources say).
    event = None  # An event's id (core/events.EventsSource).
    place = None  # A place's id (core/places.PlacesSource).
    thing = None  # A category's key (core/things.ThingsSource).

    @property
    def subject(self) -> str | None:
        """The subject its line stands for (a person, a place, an event: its « … »
        menu, TagKind.row_verbs); None: none."""
        return None

    def proposed_of(self, member) -> str | None:
        """The category a member is shown under (ThingsSource); None: none."""
        return None

    def confirms(self, members: list) -> tuple[str, str] | None:
        """What a band of these members is proposed as, to confirm all at once
        from its header (« Peut-être Lucie »): its subject and name; None: nothing."""
        return None

    def shows(self, library: Library) -> str:
        """The type of the container shown: its traits are in play (core/traits)."""
        return self.container

    def follows_marks(self, library: Library) -> bool:
        """Its elements change with the marks (a rule on ratings)."""
        return False

    def attributes(self, library: Library) -> frozenset[str]:
        """The attributes its elements are found by (a rule's)."""
        return frozenset()

    def tag(self, library: Library) -> str | None:
        """The tag that stands for it in the search bar (None: all photos)."""
        return self.label

    def empty_text(self, library: Library) -> str:
        """What the middle says when it shows nothing (no search)."""
        return "Aucun fichier ici."

    def as_rule(self, library: Library, query: Query) -> tuple[str, Query] | None:
        """« Enregistrer » with ``query``: the rule's base (« all », « recent »,
        « checked ») and its criteria; None when it cannot be a rule."""
        return "all", query

    def found(self, members: list, matches) -> list:
        """Its members a search finds (``matches``: a test of a photo)."""
        return [e for e in members if matches(e)]

    def photos_of(self, members: list) -> list:
        """The photos behind its members (what the suggestions count among)."""
        return members

    def checked(self, library: Library, selection) -> list:
        """Its members checked, those still there."""
        return [e for e in map(library.get, selection) if e is not None]


@dataclass(frozen=True)
class AllSource(BaseSource):
    label: str = "Toutes les photos"
    key = "all"

    def tag(self, library: Library) -> str | None:
        return None

    def empty_text(self, library: Library) -> str:
        return "Les dossiers ouverts ne contiennent aucun fichier."

    of_library = True

    def elements(self, library: Library) -> Iterable[Element]:
        return library.elements()


@dataclass(frozen=True)
class CheckedSource(BaseSource):
    """« Photos cochées »: the selection is a view like any other."""

    label: str = "Photos cochées"
    key = "checked"
    container = "Selection"

    def empty_text(self, library: Library) -> str:
        return "Aucune photo cochée.\nCliquez sur la pastille ronde d'une photo pour la cocher."

    def as_rule(self, library: Library, query: Query) -> tuple[str, Query] | None:
        return "checked", query

    def elements(self, library: Library) -> Iterable[Element]:
        return library.checked()


@dataclass(frozen=True)
class RecentSource(BaseSource):
    """« Derniers ajouts »: files copied in the last ``days`` days."""

    days: int = 30
    label: str = "Derniers ajouts"
    key = "recent"
    container = "Recent"

    def empty_text(self, library: Library) -> str:
        return f"Aucune photo ajoutée ces {self.days} derniers jours."

    def as_rule(self, library: Library, query: Query) -> tuple[str, Query] | None:
        return "recent", query

    of_library = True

    def elements(self, library: Library) -> Iterable[Element]:
        limit = time.time() - self.days * 86400
        return [e for e in library.elements() if e.added >= limit]


@dataclass(frozen=True)
class FolderSource(BaseSource):
    folder: Path
    recursive: bool = True
    container = "Volume"

    def tag(self, library: Library) -> str | None:
        return f"Dossier : {self.folder.name}"

    def empty_text(self, library: Library) -> str:
        return "Ce dossier ne contient aucun fichier."

    def as_rule(self, library: Library, query: Query) -> tuple[str, Query] | None:
        return "all", query.add(FolderCriterion(self.folder))  # The folder becomes a criterion.
    @property
    def label(self) -> str:
        return self.folder.name

    @property
    def key(self) -> str:
        return f"folder:{self.folder}"

    of_library = True

    def elements(self, library: Library) -> Iterable[Element]:
        if self.recursive:
            inside = folder_within(self.folder)
            return [e for e in library.elements() if inside(e.folder_text)]
        return [e for e in library.elements() if e.folder == self.folder]


@dataclass(frozen=True)
class TrashSource(BaseSource):
    label: str = "Corbeille"
    key = "trash"
    in_trash = True
    container = "Trash"
    by_episodes = False  # Photos to look at one by one, to restore or destroy.

    def empty_text(self, library: Library) -> str:
        return "La corbeille est vide."

    def as_rule(self, library: Library, query: Query) -> tuple[str, Query] | None:
        return None

    def elements(self, library: Library) -> Iterable[Element]:
        return [element for _, element in library.trashed()]


@dataclass(frozen=True)
class CollectionSource(BaseSource):
    """An album (its photos) or a rule (the photos its criteria find)."""

    collection_id: str
    label: str = "Collection"

    @property
    def key(self) -> str:
        return f"collection:{self.collection_id}"

    def shows(self, library: Library) -> str:
        collection = library.collections.get(self.collection_id)
        return "Album" if collection is None or collection.is_album else "SavedSearch"

    def follows_marks(self, library: Library) -> bool:
        collection = library.collections.get(self.collection_id)
        return collection is not None and not collection.is_album and collection.query.follows_marks

    def attributes(self, library: Library) -> frozenset[str]:
        collection = library.collections.get(self.collection_id)
        if collection is None or collection.is_album:
            return frozenset()
        return collection.query.expression.attributes()

    def tag(self, library: Library) -> str | None:
        collection = library.collections.get(self.collection_id)
        if collection is None:
            return self.label
        return f"{'Album' if collection.is_album else 'Règle'} : {collection.name}"

    def empty_text(self, library: Library) -> str:
        collection = library.collections.get(self.collection_id)
        if collection is not None and collection.is_album:
            return "Cet album est vide.\nCochez des photos, puis « Album » en bas pour les y mettre."
        return "Aucune photo ne correspond à cette règle pour l'instant."

    def as_rule(self, library: Library, query: Query) -> tuple[str, Query] | None:
        """A rule refined: same base, its criteria and the new ones; an album
        is not a search."""
        rule = library.collections.get(self.collection_id)
        if rule is None or rule.is_album:
            return None
        for criterion in rule.query.criteria:
            query = query.add(criterion)
        return rule.base, query

    def elements(self, library: Library) -> Iterable[Element]:
        collection = library.collections.get(self.collection_id)
        if collection is None:
            return []
        if collection.is_album:
            return library.elements_of(collection.members)
        if self.collection_id in _resolving:  # A rule that names itself: nothing.
            return []
        _resolving.add(self.collection_id)
        try:
            base = {"recent": RecentSource(), "checked": CheckedSource()}.get(collection.base,
                                                                                AllSource())
            matches = collection.query.expression.bound(LibraryResolver(library)).test()
            return [e for e in base.elements(library) if matches(e)]
        finally:
            _resolving.discard(self.collection_id)


_resolving: set[str] = set()  # Rules being evaluated, against loops.


@dataclass(frozen=True)
class PersonSource(BaseSource):
    """A person's photos: those she is named on, or evidently is (core/naming.depicting)."""

    person_id: str
    label: str = "Personne"
    container = "Subject"

    @property
    def key(self) -> str:
        return f"person:{self.person_id}"

    def tag(self, library: Library) -> str | None:
        person = library.people.get(self.person_id)
        return f"Personne : {person.name if person else self.label}"

    def empty_text(self, library: Library) -> str:
        return "Aucune photo de cette personne ici."

    def as_rule(self, library: Library, query: Query) -> tuple[str, Query] | None:
        from .search import PersonCriterion
        return "all", query.add(PersonCriterion(self.person_id, self.label))  # The person becomes a criterion.

    def elements(self, library: Library) -> Iterable[Element]:
        from .naming import depicting
        return library.elements_of(depicting(library, self.person_id))


def collection_members(library: Library, collection_id: str) -> frozenset[Path]:
    """The photos of a collection now, for ``Query.bind``."""
    return frozenset(e.path for e in CollectionSource(collection_id).elements(library))


@dataclass(frozen=True)
class LibraryResolver:
    """What the library tells the conditions whose values it holds or works
    out (core/search.Resolver): asked of the origin of their attribute."""

    library: Library

    def members(self, condition) -> frozenset[Path]:
        return condition.origin.members(self.library, condition)


@dataclass(frozen=True)
class View:
    source: Source
    query: Query = field(default_factory=Query)
    newest_first: bool = True

    @property
    def label(self) -> str:
        return self.source.label

    def with_query(self, query: Query) -> View:
        return View(self.source, query, self.newest_first)

    def elements(self, library: Library, given: Iterable[Element] | None = None) -> list[Element]:
        """Its elements by date; ``given``: its source's, already read."""
        members = self.source.elements(library) if given is None else given
        if self.query:
            matches = self.query.expression.bound(LibraryResolver(library)).test()
            found = self.source.found(members, matches)
        else:
            found = list(members)
        if self.source.keeps_order:
            return found
        if self.source.of_library:  # The library's own: it knows their order.
            found = library.in_date_order(found)
            if self.newest_first:
                found.reverse()
        else:
            found.sort(key=_by_date, reverse=self.newest_first)
        return found


_by_date = attrgetter("sort_key")
