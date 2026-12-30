"""Collections: albums, which list photos, and rules, which describe them
(a saved search). Both are handled the same way: a view, a target.

They are the user's work, so they live in the universe (docs/05, migration
step 3): an ``Album`` contains elements (links ``contains``, ordered by a
position on the link), a ``SavedSearch`` keeps its criteria; both are held
by the space (``holds``, decision A12). Every change is one operation of
the person, undone through the engine's journal.

The POC kept them in ``collections.json``: ``read_poc_collections`` reads
that file for the one-time take-up; it is never written again nor erased.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from photospaces.engine import Engine, EngineError, current_author
from photospaces.engine.engine import HOLDS

from .search import Query, query_from_list, query_to_list
from .storage import read_json

CONTAINS = "contains"
POC_FILE = "collections.json"


def default_data_dir() -> Path:
    """The universe's data folder: the person's own, or another universe's
    beside it (core/universes: « photospaces-tempo »)."""
    if override := os.environ.get("PHOTOSPACES_DATA_DIR"):
        return Path(override)
    from .universes import suffix
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / f"PhotoSpaces{suffix()}"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / f"PhotoSpaces{suffix()}"
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / f"photospaces{suffix()}"


class CollectionKind(StrEnum):
    ALBUM = "album"
    RULE = "rule"


# What a rule searches before its criteria (a view of the left column).
RULE_BASES = ("all", "recent", "checked")

TYPE_FOR_KIND = {CollectionKind.ALBUM: "Album", CollectionKind.RULE: "SavedSearch"}


@dataclass(frozen=True)
class Collection:
    """What the interface reads of a collection: a snapshot of the universe."""

    id: str
    name: str
    kind: CollectionKind
    members: tuple[str, ...] = ()  # An album: its elements, in order.
    query: Query = field(default_factory=Query)  # A rule: its criteria.
    base: str = "all"  # A rule: where it searches (RULE_BASES).
    # Its views kept (trait Presented): presentation key (« slideshow »,
    # « book ») → its settings (seconds, grouping's key, template).
    views: dict = field(default_factory=dict)

    def view(self, presentation: str) -> dict | None:
        return self.views.get(presentation)

    @property
    def is_album(self) -> bool:
        return self.kind is CollectionKind.ALBUM


@dataclass(frozen=True)
class Change:
    """A collection changed: which one, and the operation (None: nothing
    to change, nothing to undo)."""

    id: str
    operation: int | None


def _views(attributes: dict) -> dict:
    """Presentation → its settings, as kept (trait Presented)."""
    views = {v["presentation"]: {k: x for k, x in v.items() if k != "presentation"}
             for v in attributes.get("views", []) if v.get("presentation")}
    old = attributes.get("presentation")
    if old and old not in views:  # The single view kept on the first days.
        views[old] = {"seconds": attributes.get("seconds", 0), "grouping": attributes.get("grouping", "")}
    return views


class CollectionStore:
    """The collections of the space, read from and written to the universe."""

    def __init__(self, engine: Engine, author: str | None = None) -> None:
        self.engine = engine
        self.author = author or current_author()

    # -- reading ------------------------------------------------------------

    def _read(self, collection_id: str) -> Collection | None:
        obj = self.engine.get(collection_id)
        if obj is None or obj.type not in ("Album", "SavedSearch"):
            return None
        a = obj.attributes
        name = a.get("name", "")
        shown = {"views": _views(a)}
        if obj.type == "Album":
            return Collection(obj.id, name, CollectionKind.ALBUM, self._members(collection_id), **shown)
        return Collection(obj.id, name, CollectionKind.RULE,
                          query=query_from_list(a.get("query", [])),
                          base=a.get("base", "all"), **shown)

    def _members(self, album: str) -> tuple[str, ...]:
        """The album's elements in order: one query."""
        rows = self.engine.db.execute(
            "SELECT lower(hex(t.id)) FROM link l JOIN object t ON t.n = l.target "
            "WHERE l.nature = ? AND l.source = ? ORDER BY json_extract(l.attributes, '$.position')",
            (CONTAINS, self.engine.key(album)))
        return tuple(row[0] for row in rows)

    def _last_position(self, album: str) -> int:
        row = self.engine.db.execute(
            "SELECT max(json_extract(attributes, '$.position')) FROM link WHERE nature = ? AND source = ?",
            (CONTAINS, self.engine.key(album))).fetchone()
        return row[0] or 0

    def __iter__(self):
        held = (self._read(link.target) for link in self.engine.links(HOLDS, source=self.engine.space))
        return iter(sorted((c for c in held if c is not None), key=lambda c: c.name.casefold()))

    def __len__(self) -> int:
        return sum(1 for _ in self)

    def get(self, collection_id: str) -> Collection | None:
        try:
            return self._read(collection_id)
        except EngineError:  # Not an identity at all.
            return None

    def albums(self) -> list[Collection]:
        return [c for c in self if c.is_album]

    def latest_albums(self) -> list[Collection]:
        """The last one put photos into first, then by name."""
        latest = self.engine.latest(CONTAINS, "source")
        return sorted(self.albums(), key=lambda a: (-latest.get(a.id, 0), a.name.casefold()))

    # -- changes ------------------------------------------------------------
    # One operation each, by the person; ``Change.operation`` is undone by
    # ``engine.undo``.

    def create_album(self, name: str, members: Iterable[str] = (), *, collection_id: str | None = None,
                     author: str | None = None, author_kind: str = "human",
                     shown: dict | None = None) -> Change:
        """``shown``: how it is played, if it is kept from a slideshow
        ({presentation, seconds, grouping})."""
        name = name.strip()
        attributes = {"name": name}
        if shown:
            attributes["views"] = [dict(shown)]
        with self.engine.operation(f"Nouvel album « {name} »", author or self.author, author_kind) as op:
            album = self.engine.create("Album", attributes, object_id=collection_id)
            self.engine.link(HOLDS, self.engine.space, album)
            self.append(album, members)
        return Change(album, op)

    def create_rule(self, name: str, query: Query, base: str = "all", *,
                    collection_id: str | None = None, author: str | None = None,
                    author_kind: str = "human") -> Change:
        if base not in RULE_BASES:
            raise ValueError(f"a rule cannot search in {base!r}")
        name = name.strip()
        with self.engine.operation(f"Nouvelle règle « {name} »", author or self.author, author_kind) as op:
            rule = self.engine.create("SavedSearch", {"name": name, "query": query_to_list(query),
                                                      "base": base}, object_id=collection_id)
            self.engine.link(HOLDS, self.engine.space, rule)
        return Change(rule, op)

    def rename(self, collection_id: str, name: str) -> Change:
        return self._update(collection_id, {"name": name.strip()}, f"Renommer « {name.strip()} »")

    def present(self, collection_id: str, presentation: str, **settings) -> Change:
        """Keep one of its views (« slideshow »: seconds, grouping; « book »:
        template, grouping); its other views stay as they are."""
        obj = self.engine.get(collection_id)
        views = {k: {"presentation": k, **v} for k, v in _views(obj.attributes).items()}
        views[presentation] = {"presentation": presentation, **settings}
        changes = {"views": list(views.values())}
        if "presentation" in obj.attributes:  # The single view of the first days, now in the list.
            changes.update(presentation=None, seconds=None, grouping=None)
        name = obj.attributes.get("name", "")
        what = {"slideshow": "le diaporama", "book": "le livre"}.get(presentation, "la vue")
        return self._update(collection_id, changes, f"Garder {what} de « {name} »")

    def set_query(self, collection_id: str, query: Query) -> Change:
        name = self.engine.get(collection_id).attributes.get("name", "")
        return self._update(collection_id, {"query": query_to_list(query)}, f"Modifier « {name} »")

    def _update(self, collection_id: str, changes: dict, text: str) -> Change:
        obj = self.engine.get(collection_id)
        if all(obj.attributes.get(k) == v for k, v in changes.items()):
            return Change(collection_id, None)
        with self.engine.operation(text, self.author) as op:
            self.engine.update(collection_id, changes, expected_rev=obj.rev)
        return Change(collection_id, op)

    def add(self, collection_id: str, members: Iterable[str]) -> Change:
        """Add elements at the end of an album; those already in stay where they are."""
        present = set(self._members(collection_id))
        new = [m for m in dict.fromkeys(members) if m not in present]
        if not new:
            return Change(collection_id, None)
        name = self.engine.get(collection_id).attributes.get("name", "")
        with self.engine.operation(f"Ajouter à « {name} »", self.author) as op:
            self.append(collection_id, new)
        return Change(collection_id, op)

    def append(self, album: str, members: Iterable[str]) -> None:
        position = self._last_position(album)
        present = set(self._members(album))
        for member in dict.fromkeys(members):
            if member not in present:
                position += 1
                self.engine.link(CONTAINS, album, member, {"position": position})

    # -- captions: on the link album → element, so the same photo can say
    # something else in another album (decided 2026-12-19, A15 V4).

    def captions(self, album: str) -> dict[str, str]:
        """Element id → its caption in this album: one query."""
        rows = self.engine.db.execute(
            "SELECT lower(hex(t.id)), json_extract(l.attributes, '$.caption') FROM link l "
            "JOIN object t ON t.n = l.target WHERE l.nature = ? AND l.source = ? "
            "AND json_extract(l.attributes, '$.caption') IS NOT NULL",
            (CONTAINS, self.engine.key(album)))
        return dict(rows.fetchall())

    def set_caption(self, album: str, member: str, caption: str) -> Change:
        """The caption of a photo in an album ("" takes it away)."""
        key = self.engine.key(member)
        row = self.engine.db.execute(
            "SELECT n FROM link WHERE nature = ? AND source = ? AND target = ?",
            (CONTAINS, self.engine.key(album), key)).fetchone() if key is not None else None
        caption = caption.strip()
        if row is None or self.captions(album).get(member, "") == caption:
            return Change(album, None)
        name = self.engine.get(album).attributes.get("name", "")
        with self.engine.operation(f"Légende dans « {name} »", self.author) as op:
            self.engine.update_link(row[0], {"caption": caption or None})
        return Change(album, op)

    def reorder(self, album: str, members: Iterable[str]) -> Change:
        """The album's elements in this order (those not named keep their
        place after them): one operation, positions counted again from 1."""
        current = self._members(album)
        wanted = [m for m in dict.fromkeys(members) if m in set(current)]
        order = wanted + [m for m in current if m not in set(wanted)]
        if tuple(order) == current:
            return Change(album, None)
        links = dict(self.engine.db.execute(
            "SELECT lower(hex(t.id)), l.n FROM link l JOIN object t ON t.n = l.target "
            "WHERE l.nature = ? AND l.source = ?", (CONTAINS, self.engine.key(album))).fetchall())
        name = self.engine.get(album).attributes.get("name", "")
        with self.engine.operation(f"Changer l'ordre de « {name} »", self.author) as op:
            for position, member in enumerate(order, 1):  # Unchanged links write nothing.
                self.engine.update_link(links[member], {"position": position})
        return Change(album, op)

    def remove(self, collection_id: str, members: Iterable[str]) -> Change:
        """Take elements out of an album: they stay everywhere else."""
        keys = [k for k in map(self.engine.key, set(members)) if k is not None]
        links = [row[0] for row in self.engine.db.execute(
            f"SELECT n FROM link WHERE nature = ? AND source = ? AND target IN ({','.join('?' * len(keys))})",
            (CONTAINS, self.engine.key(collection_id), *keys))] if keys else []
        if not links:
            return Change(collection_id, None)
        name = self.engine.get(collection_id).attributes.get("name", "")
        with self.engine.operation(f"Retirer de « {name} »", self.author) as op:
            for link in links:
                self.engine.unlink(link)
        return Change(collection_id, op)

    def delete(self, collection_id: str) -> Change:
        """The collection only: its photos are untouched."""
        name = self.engine.get(collection_id).attributes.get("name", "")
        with self.engine.operation(f"Supprimer « {name} »", self.author) as op:
            for link in (self.engine.links(CONTAINS, source=collection_id)
                         + self.engine.links(HOLDS, target=collection_id)):
                self.engine.unlink(link.id)
            self.engine.delete(collection_id)
        return Change(collection_id, op)


# -- the POC's file, read once for the take-up ---------------------------------------


@dataclass(frozen=True)
class PocCollection:
    id: str
    name: str
    kind: CollectionKind
    paths: tuple[Path, ...] = ()
    query: Query = field(default_factory=Query)
    base: str = "all"


def read_poc_collections(folder: Path) -> list[PocCollection]:
    """What ``<data>/collections.json`` holds (its ``.bak`` if damaged)."""
    data = read_json(Path(folder) / POC_FILE)
    if data is None:
        return []
    return [PocCollection(
        id=c["id"], name=c["name"], kind=CollectionKind(c["kind"]),
        paths=tuple(Path(p) for p in c.get("paths", ())),
        query=query_from_list(c.get("query", [])), base=c.get("base", "all"),
    ) for c in data.get("collections", [])]
