"""Collections: albums, which list photos, and rules, which describe them
(a saved search). Both are handled the same way: a view, a target.

They are the user's own work, so they are not kept in the index (a
disposable cache) but in the application's data folder, never in the photo
folders. Every change rewrites the file atomically and keeps the previous
version as a backup.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import uuid
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path

from .search import Query, query_from_list, query_to_list

FORMAT_VERSION = 1


def default_data_dir() -> Path:
    if override := os.environ.get("PHOTOSPACES_DATA_DIR"):
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "PhotoSpaces"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "PhotoSpaces"
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "photospaces"


class CollectionKind(StrEnum):
    ALBUM = "album"
    RULE = "rule"


# What a rule searches before its criteria (a view of the left column).
RULE_BASES = ("all", "recent", "checked")


@dataclass(frozen=True)
class Collection:
    id: str
    name: str
    kind: CollectionKind
    paths: tuple[Path, ...] = ()  # An album: its photos, in order.
    query: Query = field(default_factory=Query)  # A rule: its criteria.
    base: str = "all"  # A rule: where it searches (RULE_BASES).
    parent: str | None = None  # For virtual folders later.

    @property
    def is_album(self) -> bool:
        return self.kind is CollectionKind.ALBUM

    def to_dict(self) -> dict:
        data = {"id": self.id, "name": self.name, "kind": self.kind.value, "parent": self.parent}
        if self.is_album:
            data["paths"] = [str(p) for p in self.paths]
        else:
            data["query"] = query_to_list(self.query)
            data["base"] = self.base
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Collection:
        return cls(
            id=data["id"], name=data["name"], kind=CollectionKind(data["kind"]),
            paths=tuple(Path(p) for p in data.get("paths", ())),
            query=query_from_list(data.get("query", [])),
            base=data.get("base", "all"), parent=data.get("parent"),
        )


class CollectionStore:
    """The collections, in memory and in ``<data>/collections.json``.
    Without a folder (tests, trial), nothing is written."""

    def __init__(self, folder: Path | None = None) -> None:
        self.path = Path(folder) / "collections.json" if folder is not None else None
        self._items: dict[str, Collection] = {}
        if self.path is not None:
            self._load()

    # -- reading ------------------------------------------------------------

    def _load(self) -> None:
        for candidate in (self.path, self.path.with_suffix(".json.bak")):
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
            except FileNotFoundError:
                continue
            except (OSError, ValueError):
                continue  # Damaged: try the backup.
            self._items = {c["id"]: Collection.from_dict(c) for c in data.get("collections", [])}
            return

    def __iter__(self):
        return iter(sorted(self._items.values(), key=lambda c: c.name.casefold()))

    def __len__(self) -> int:
        return len(self._items)

    def get(self, collection_id: str) -> Collection | None:
        return self._items.get(collection_id)

    def albums(self) -> list[Collection]:
        return [c for c in self if c.is_album]

    # -- changes --------------------------------------------------------------
    # Each returns the new state; ``put`` sets any state back (for undo).

    def create_album(self, name: str, paths=()) -> Collection:
        album = Collection(uuid.uuid4().hex, name.strip(), CollectionKind.ALBUM,
                           tuple(dict.fromkeys(paths)))
        return self.put(album.id, album)

    def create_rule(self, name: str, query: Query, base: str = "all") -> Collection:
        if base not in RULE_BASES:
            raise ValueError(f"a rule cannot search in {base!r}")
        rule = Collection(uuid.uuid4().hex, name.strip(), CollectionKind.RULE, query=query, base=base)
        return self.put(rule.id, rule)

    def rename(self, collection_id: str, name: str) -> Collection:
        return self.put(collection_id, replace(self._items[collection_id], name=name.strip()))

    def add(self, collection_id: str, paths) -> Collection:
        """Add photos at the end of an album; those already in stay where they are."""
        album = self._items[collection_id]
        return self.put(collection_id, replace(album, paths=tuple(dict.fromkeys(album.paths + tuple(paths)))))

    def remove(self, collection_id: str, paths) -> Collection:
        """Take photos out of an album: they stay everywhere else."""
        gone = set(paths)
        album = self._items[collection_id]
        return self.put(collection_id, replace(album, paths=tuple(p for p in album.paths if p not in gone)))

    def delete(self, collection_id: str) -> None:
        """The collection only: its photos are untouched."""
        self.put(collection_id, None)

    def put(self, collection_id: str, collection: Collection | None) -> Collection | None:
        if collection is None:
            self._items.pop(collection_id, None)
        else:
            self._items[collection_id] = collection
        self._save()
        return collection

    def _save(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": FORMAT_VERSION, "collections": [c.to_dict() for c in self]}
        temporary = self.path.with_name(f"{self.path.name}.{uuid.uuid4().hex}.tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        if self.path.exists():
            shutil.copy2(self.path, self.path.with_suffix(".json.bak"))
        os.replace(temporary, self.path)
