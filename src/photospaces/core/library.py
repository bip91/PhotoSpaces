"""The library: opened folders, their elements, the selection and the trash."""

from __future__ import annotations

import os
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from photospaces.engine import (
    Engine, current_author, forget, known_files, memory_universe, register, volume_for,
)
from photospaces.engine.engine import SYSTEM

from .elements import Element, Kind, make_element
from .collections import CollectionKind, CollectionStore, read_poc_collections
from .edits import EditStore, read_poc_edits
from .index import Index
from .paths import relative_to, within
from .scan import iter_files
from .selection import Selection
from .trash import Trash, TrashEntry, TrashError


FAVORITE = 5  # ★ of the POC: the top rating.


@dataclass
class RefreshResult:
    added: int = 0
    changed: int = 0
    removed: int = 0


@dataclass
class TrashResult:
    entries: list[TrashEntry] = field(default_factory=list)
    failed: list[tuple[Path, str]] = field(default_factory=list)


class Library:
    """Without an index, everything stays in memory. With one, folders open
    at once from the index and only new or modified files are read again."""

    def __init__(self, index: Index | None = None,
                 engine: Engine | None = None, poc_data: Path | None = None) -> None:
        self.roots: list[Path] = []
        self.selection = Selection()
        self.index = index
        self._elements: dict[Path, Element] = {}
        self._trashes: dict[Path, Trash] = {}
        self._pending_dates: set[Path] = set()
        # The object engine (docs/05), taking over step by step (migration
        # plan). Without one, a universe in memory: one code path everywhere.
        self.engine = engine if engine is not None else memory_universe()
        self._volumes: dict[Path, str] = {}  # Opened folder → its volume.
        self.author = current_author()  # Who the person's operations are by.
        # Albums and rules, in the universe (migration step 3).
        self.collections = CollectionStore(self.engine, self.author)
        # Edit recipes, in the universe (step 4); the originals are never modified.
        self.edits = EditStore(self)
        # The POC's data folder: what it kept there is taken up once.
        self._poc_data = poc_data
        self._take_up_poc_collections()

    # -- folders ------------------------------------------------------------

    def open_folder(self, folder: Path, *, read_dates: bool = True) -> int:
        """Open a folder (read-only) and scan it. Returns its number of elements.

        With ``read_dates=False`` the folder opens at once; capture dates are
        then read in the background (``pending_dates`` / ``apply_dates``).
        """
        root = self.add_folder(folder)
        if root is None:
            return 0
        self.refresh(root, read_dates=read_dates)
        self.register_identities(root)
        return sum(1 for e in self._elements.values() if e.root == root)

    def add_folder(self, folder: Path) -> Path | None:
        """First step of opening: register the folder and show what the index
        knows, without touching the disk. None if the folder is already open."""
        root = Path(folder).resolve()
        if any(root.is_relative_to(r) for r in self.roots):
            return None
        for inner in [r for r in self.roots if r.is_relative_to(root)]:
            self.close_folder(inner)
        self.roots.append(root)
        self._trashes[root] = Trash(root)
        if self.index is not None:
            for element, date_read in self.index.load(root):
                self._elements[element.path] = element
                if not date_read:
                    self._pending_dates.add(element.path)
        self._volumes[root] = volume_for(self.engine, root)
        self._identify(root)
        self._take_up_poc_favorites(root)
        return root

    def refresh(
        self,
        root: Path,
        *,
        files: Iterable[tuple[Path, os.stat_result]] | None = None,
        read_dates: bool = False,
    ) -> RefreshResult:
        """Second step: bring the folder in line with the disk.

        ``files`` is the output of ``scan.iter_files(root)``; the UI may compute
        it in a worker thread and pass it here, on the main thread.
        """
        root = Path(root).resolve()
        if files is None:
            files = iter_files(root)
        result = RefreshResult()
        known = {p: e for p, e in self._elements.items() if e.root == root}
        seen: set[Path] = set()
        for path, st in files:
            seen.add(path)
            old = known.get(path)
            unchanged = old is not None and old.size == st.st_size and old.mtime == st.st_mtime
            if unchanged and not (read_dates and path in self._pending_dates):
                continue
            element = make_element(path, root, stat=st, read_date=read_dates)
            self._elements[path] = element
            if element.kind is Kind.PHOTO and not read_dates:
                self._pending_dates.add(path)
            else:
                self._pending_dates.discard(path)
            if old is None:
                result.added += 1
            elif not unchanged:
                result.changed += 1
        gone = [p for p in known if p not in seen]
        for path in gone:
            del self._elements[path]
        self._pending_dates.difference_update(gone)
        self.selection.uncheck(gone)
        result.removed = len(gone)
        self._sync_identities(root, seen)
        self._take_up_poc_album_members(root)
        self._take_up_poc_edits(root)
        if self.index is not None:
            self.index.replace_root(
                root,
                (e for e in self._elements.values() if e.root == root),
                self._pending_dates,
            )
        return result

    def close_folder(self, root: Path) -> None:
        root = Path(root).resolve()
        self.roots.remove(root)
        del self._trashes[root]
        del self._volumes[root]
        gone = [p for p, e in self._elements.items() if e.root == root]
        for path in gone:
            del self._elements[path]
        self._pending_dates.difference_update(gone)
        self.selection.uncheck(gone)

    # -- identities (engine) ------------------------------------------------
    # Every file of an opened folder is represented by an element of the
    # universe; the folder is its volume (docs/05, migration step 1).

    def volume_of(self, root: Path) -> str:
        return self._volumes[root]

    def _identify(self, root: Path) -> None:
        """Give each element of the folder the identity the universe knows."""
        known = known_files(self.engine, self._volumes[root])
        relative = relative_to(root)
        for path, element in list(self._elements.items()):
            if element.root != root:
                continue
            entry = known.get(relative(path))
            identity = entry.element if entry is not None else None
            if element.id != identity:
                self._elements[path] = replace(element, id=identity)

    def _sync_identities(self, root: Path, seen: set[Path]) -> None:
        """After a refresh: files the universe knows but the disk no longer
        has are forgotten (an element the user worked on is kept). Files
        in the folder's trash are still the user's: they stay known."""
        volume = self._volumes[root]
        relative = relative_to(root)
        present = {relative(p) for p in seen}
        present |= {relative(e.original) for e in self._trashes[root].entries()}
        vanished = [p for p in known_files(self.engine, volume) if p not in present]
        if vanished:
            forget(self.engine, volume, vanished)
        self._identify(root)

    def ensure_identities(self, paths: Iterable[Path]) -> None:
        """Register now the given files that have no identity yet: a mark set
        while the folder is still being registered must not be lost."""
        by_root: dict[Path, list[Path]] = {}
        for path in paths:
            element = self._elements.get(path)
            if element is not None and element.id is None:
                by_root.setdefault(element.root, []).append(path)
        for root, pending in by_root.items():
            self._register(root, pending)

    def _register(self, root: Path, paths: list[Path]) -> None:
        """One operation: the files get their elements in the universe."""
        relative = relative_to(root)
        created = register(self.engine, self._volumes[root],
                           [(relative(p), self._elements[p].kind.value) for p in paths])
        for path in paths:
            self._elements[path] = replace(self._elements[path], id=created[relative(path)])

    def pending_identities(self, root: Path) -> list[Path]:
        """Files of the folder without an identity yet."""
        return sorted(p for p, e in self._elements.items() if e.root == root and e.id is None)

    def register_identities(self, root: Path, limit: int | None = None) -> int:
        """Register up to ``limit`` new files (one operation); how many were."""
        pending = self.pending_identities(root)[:limit]
        if pending:
            self._register(root, pending)
        return len(pending)

    def root_of(self, path: Path) -> Path | None:
        for root in self.roots:
            if within(root)(path):
                return root
        return None

    # -- elements -----------------------------------------------------------

    def elements(self) -> list[Element]:
        return list(self._elements.values())

    def get(self, path: Path) -> Element | None:
        return self._elements.get(path)

    def __len__(self) -> int:
        return len(self._elements)

    def checked(self) -> list[Element]:
        return [self._elements[p] for p in self.selection if p in self._elements]

    def pending_dates(self) -> list[Path]:
        """Photos whose capture date has not been read yet."""
        return sorted(self._pending_dates)

    def apply_dates(self, dates: Iterable[tuple[Path, datetime | None]]) -> list[Element]:
        """Record capture dates read in the background (by ``exif.read_capture_date``).
        Pass them in batches: each call is one index transaction."""
        updated, recorded = [], []
        for path, taken_at in dates:
            self._pending_dates.discard(path)
            element = self._elements.get(path)
            if element is None:
                continue
            element = replace(element, taken_at=taken_at)
            self._elements[path] = element
            updated.append(element)
            recorded.append((path, taken_at))
        if self.index is not None and recorded:
            self.index.set_dates(recorded)
        return updated

    # -- marks (engine) -----------------------------------------------------
    # ★ is the top rating of the element (trait Rateable, xmp:Rating 5): it
    # belongs to the element, so it follows it through the trash, a restart,
    # a change of the file's content (docs/05, migration step 2).

    def rating(self, path: Path) -> int | None:
        element = self._elements.get(path)
        if element is None or element.id is None:
            return None
        obj = self.engine.get(element.id)
        return obj.attributes.get("rating") if obj is not None else None

    def is_favorite(self, path: Path) -> bool:
        return self.rating(path) == FAVORITE

    def set_favorite(self, paths: Iterable[Path], favorite: bool) -> int | None:
        """Mark or unmark ★, as one operation of the person. Returns the
        operation (for undo), or None when nothing changed."""
        paths = [p for p in paths if p in self._elements]
        self.ensure_identities(paths)
        rating = FAVORITE if favorite else None
        changes = [self._elements[p].id for p in paths if self.rating(p) != rating]
        if not changes:
            return None
        name = "★ Préférées" if favorite else "Retrait des ★"
        with self.engine.operation(name, self.author) as op:
            for element in changes:
                obj = self.engine.get(element)
                self.engine.update(element, {"rating": rating}, expected_rev=obj.rev)
        return op

    def _take_up_poc_collections(self) -> None:
        """The POC kept albums and rules in ``collections.json``: created once
        in the universe, with the same identities (rules citing a collection
        keep working). Album photos follow folder by folder, as they open."""
        if self._poc_data is None or self.engine.meta("poc_collections_taken"):
            return
        for poc in read_poc_collections(self._poc_data):
            if self.collections.get(poc.id) is not None:
                continue  # Taken up before an interruption.
            if poc.kind is CollectionKind.ALBUM:
                self.collections.create_album(poc.name, collection_id=poc.id,
                                              author=SYSTEM, author_kind="system")
            else:
                self.collections.create_rule(poc.name, poc.query, poc.base, collection_id=poc.id,
                                             author=SYSTEM, author_kind="system")
        self.engine.set_meta("poc_collections_taken", "done")

    def _take_up_poc_album_members(self, root: Path) -> None:
        key = f"poc_album_members_taken:{root}"
        if self._poc_data is None or self.engine.meta(key):
            return
        inside = within(root)
        for poc in read_poc_collections(self._poc_data):
            paths = [p for p in poc.paths if inside(p) and p in self._elements]
            if poc.kind is not CollectionKind.ALBUM or not paths or self.collections.get(poc.id) is None:
                continue
            members = self.ids_of(paths)
            with self.engine.operation(f"Reprise de l'album du POC : {poc.name}", SYSTEM, "system"):
                self.collections._append(poc.id, members)
        self.engine.set_meta(key, "done")

    def _take_up_poc_edits(self, root: Path) -> None:
        """The POC kept recipes in ``edits.json``, by path: taken up folder by
        folder as they open, once, by a system operation."""
        key = f"poc_edits_taken:{root}"
        if self._poc_data is None or self.engine.meta(key):
            return
        inside = within(root)
        recipes = {p: r for p, r in read_poc_edits(self._poc_data).items()
                   if inside(p) and p in self._elements}
        if recipes:
            self.edits.put(recipes, f"Reprise des retouches du POC : {root.name}", SYSTEM, "system")
        self.engine.set_meta(key, "done")

    def ids_of(self, paths: Iterable[Path]) -> list[str]:
        """The identities of these files, in order (registered now if need be)."""
        paths = [p for p in paths if p in self._elements]
        self.ensure_identities(paths)
        return [self._elements[p].id for p in paths]

    def elements_of(self, ids: Iterable[str]) -> list[Element]:
        """The elements with these identities, in order, that are here now
        (in an opened folder, not in the trash)."""
        by_id = {e.id: e for e in self._elements.values() if e.id is not None}
        return [by_id[i] for i in ids if i in by_id]

    def _take_up_poc_favorites(self, root: Path) -> None:
        """The POC kept ★ in the index (a cache). Taken up once per folder by
        a system operation; the index is not read for them again, nor erased."""
        key = f"poc_favorites_taken:{root}"
        if self.index is None or self.engine.meta(key):
            return
        paths = [p for p in self.index.load_favorites(root) if p in self._elements]
        self.ensure_identities(paths)
        todo = [self._elements[p].id for p in paths if self.rating(p) != FAVORITE]
        if todo:
            with self.engine.operation(f"Reprise des ★ du POC : {root.name}", SYSTEM, "system"):
                for element in todo:
                    obj = self.engine.get(element)
                    self.engine.update(element, {"rating": FAVORITE}, expected_rev=obj.rev)
        self.engine.set_meta(key, "done")

    # -- trash --------------------------------------------------------------

    def trash(self, paths: Iterable[Path]) -> TrashResult:
        """Move files to their root's trash. They leave every view but the trash,
        and the selection."""
        result = TrashResult()
        for path in paths:
            root = self.root_of(path)
            if root is None:
                result.failed.append((path, "hors des dossiers ouverts"))
                continue
            try:
                entry = self._trashes[root].put(path)
            except TrashError as error:
                result.failed.append((path, str(error)))
                continue
            self._elements.pop(entry.original, None)
            self._pending_dates.discard(entry.original)
            self.selection.set_checked(entry.original, False)
            result.entries.append(entry)
        if self.index is not None and result.entries:
            self.index.remove(e.original for e in result.entries)
        return result

    def restore(self, entries: Iterable[TrashEntry]) -> list[Path]:
        restored = []
        for entry in entries:
            root = self.root_of(entry.original)
            if root is None:
                raise TrashError(f"{entry.original} n'est plus dans un dossier ouvert")
            path = self._trashes[root].restore(entry.id)
            self._elements[path] = make_element(path, root)
            self._identify(root)  # The universe kept its identity.
            element = self._elements[path]
            if self.index is not None:
                self.index.upsert([element])
            restored.append(path)
        return restored

    def trashed(self) -> list[tuple[TrashEntry, Element]]:
        """Trash content, as elements pointing at the stored files."""
        items = []
        for root, trash in self._trashes.items():
            for entry in trash.entries():
                if entry.stored.exists():
                    element = make_element(entry.stored, root, name=entry.original.name)
                    items.append((entry, element))
        return items

    def trash_count(self) -> int:
        return sum(len(trash) for trash in self._trashes.values())

    def empty_trash(self) -> int:
        """« Vider la corbeille »: destructive. The UI must confirm first."""
        return sum(trash.empty() for trash in self._trashes.values())
