"""The library: opened folders, their elements, the selection and the trash."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime
from operator import attrgetter
from pathlib import Path

from photospaces.engine import (
    EffectError, Engine, current_author, forget, known_files, memory_universe, register, volume_for,
)
from photospaces.engine.engine import HOLDS, SYSTEM

from .elements import Element, Kind, kind_for, make_element
from .traits import kind_traits
from .layouts import LayoutStore
from .tags import Tags
from .cameras import Cameras
from .events import EventStore
from .places import PlaceStore
from .records import Records
from .things import ThingStore
from .people import PeopleStore
from .collections import CollectionKind, CollectionStore, read_poc_collections
from .containers import ensure_standard
from .edits import EditStore, read_poc_edits
from .index import Index
from .paths import relative_to, within
from .scan import TRASH_DIR_NAME, iter_files
from .selection import Selection
from .thumbnails import Stamp
from .trash import Trash, TrashEntry, TrashError
from .trash_effects import TRASH_DESTROY, TRASH_MOVE, TrashDestroy, TrashMove


FAVORITE = 5  # ★ of the POC: the top rating, read as STARS stars.
STARS = 3  # A rating is 0 to 3 stars (decided 2026-12-19).
IN_TRASH = "in_trash"  # Element → the space's Trash, while its file is in a trash folder.


@dataclass
class RefreshResult:
    added: int = 0
    changed: int = 0
    removed: int = 0
    # The folder could not be reached (a disk unplugged, a share away): nothing
    # was changed, its photos stay as the index and the universe know them.
    unplugged: bool = False


@dataclass
class TrashResult:
    entries: list[TrashEntry] = field(default_factory=list)
    failed: list[tuple[Path, str]] = field(default_factory=list)
    operation: int | None = None  # For undo; None if nothing moved.


@dataclass
class RestoreResult:
    paths: list[Path] = field(default_factory=list)
    operation: int | None = None



class _Elements(dict):
    """The elements by path; knows them by identity and in date order too,
    made again only after a change (perf review, 2026-12-19)."""

    def __init__(self) -> None:
        super().__init__()
        self._changed()

    def _changed(self) -> None:
        self._by_id: dict[str, Element] | None = None
        self._in_order: list[Element] | None = None

    def __setitem__(self, path, element) -> None:
        super().__setitem__(path, element)
        self._changed()

    def __delitem__(self, path) -> None:
        super().__delitem__(path)
        self._changed()

    def pop(self, *args):
        self._changed()
        return super().pop(*args)

    def update(self, *args, **kwargs) -> None:
        super().update(*args, **kwargs)
        self._changed()

    def clear(self) -> None:
        super().clear()
        self._changed()

    def setdefault(self, *args):
        self._changed()
        return super().setdefault(*args)

    def popitem(self):
        self._changed()
        return super().popitem()

    def in_order(self) -> list[Element]:
        """All of them by date, then name; sorted once after a change."""
        if self._in_order is None:
            self._in_order = sorted(self.values(), key=attrgetter("sort_key"))
        return self._in_order

    def by_id(self) -> dict[str, Element]:
        if self._by_id is None:
            self._by_id = {e.id: e for e in self.values() if e.id is not None}
        return self._by_id

class Library:
    """Without an index, everything stays in memory. With one, folders open
    at once from the index and only new or modified files are read again."""

    def __init__(self, index: Index | None = None,
                 engine: Engine | None = None, poc_data: Path | None = None) -> None:
        self.roots: list[Path] = []
        # Opened folders that cannot be reached now (``reachable``): unplugged,
        # not empty; their photos are kept, searchable, from the index.
        self.unplugged: set[Path] = set()
        self.selection = Selection()
        self.index = index
        self._elements = _Elements()
        self._trashes: dict[Path, Trash] = {}
        self._pending_dates: set[Path] = set()
        self.dates_read = 0  # Batches of dates read so far: what is worked out from the dates is kept until the next.
        # The object engine (docs/05), taking over step by step (migration
        # plan). Without one, a universe in memory: one code path everywhere.
        self.engine = engine if engine is not None else memory_universe()
        self._volumes: dict[Path, str] = {}  # Opened folder → its volume.
        self.author = current_author()  # Who the person's operations are by.
        # Albums and rules, in the universe (migration step 3).
        self.collections = CollectionStore(self.engine, self.author)
        self.layouts = LayoutStore(self.engine, self.author)  # The person's page templates.
        self.people = PeopleStore(self.engine, self.author)  # Who is on the photos (core/people).
        self.things = ThingStore(self.engine, self.author)  # What they show (core/things).
        # The tree of tags, its kinds composed (core/tags); the nodes made before
        # its root go under it, once.
        self.places = PlaceStore(self.engine, self.author)  # Where they were taken (core/places).
        self.events = EventStore(self.engine, self.author)  # What they were taken during (core/events).
        self.tags = Tags(self.engine, [self.people, self.things, self.places, self.events], self.author)
        self.cameras = Cameras(self.engine, self.author)  # Their clocks, as corrected (core/cameras).
        self.records = Records()  # « Autres données »: the small objects (core/records).
        self.tags.tidy()
        # Edit recipes, in the universe (step 4); the originals are never modified.
        self.edits = EditStore(self)
        # The POC's data folder: what it kept there is taken up once.
        self._poc_data = poc_data
        self._take_up_poc_collections()
        # The trash moves files: external effects of the engine's operations.
        self.engine.register_effect(TRASH_MOVE, TrashMove(self))
        self.engine.register_effect(TRASH_DESTROY, TrashDestroy(self))
        self.trash_divergences: list[str] = []  # Universe and trash manifests disagree.
        # The space's standard containers (step 6): « Toutes les photos »…
        ensure_standard(self)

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
        if not self.reachable(root):
            self.unplugged.add(root)
            return root
        self._arrived(root)
        return root

    def _arrived(self, root: Path) -> None:
        """What waits for the folder's disk to be there."""
        self.engine.recover()  # Effects interrupted on this volume, now that it is here.
        self._take_up_trash(root)
        self._take_up_poc_favorites(root)

    def reachable(self, root: Path) -> bool:
        """Whether the opened folder is there to be read. Not there: missing,
        unreadable, or empty while it is known to hold files (a mount point
        without its disk: an empty folder never makes its photos forgotten)."""
        try:
            with os.scandir(root) as entries:
                if next(entries, None) is not None:
                    return True
        except OSError:
            return False
        return not any(e.root == root for e in self._elements.values()) \
            and not known_files(self.engine, self._volumes[root])

    def look_for_disks(self) -> tuple[list[Path], list[Path]]:
        """The opened folders back (to scan again) and those gone since the
        last look (unplugged now: kept as they are). Cheap: a look at each."""
        back = [r for r in self.unplugged if self.reachable(r)]
        gone = [r for r in self.roots if r not in self.unplugged and not os.path.isdir(r)]
        self.unplugged.update(gone)
        return back, gone

    def is_unplugged(self, element: Element) -> bool:
        """The element's folder cannot be reached now: its file can't be read."""
        return bool(self.unplugged) and element.root in self.unplugged

    def stamp(self, path: Path) -> Stamp | None:
        """For a file whose disk is unplugged, what the index knows of it: its
        thumbnail is found in the cache by it (core/thumbnails). None otherwise."""
        if not self.unplugged:
            return None
        element = self._elements.get(path)
        if element is None or element.root not in self.unplugged:
            return None
        return Stamp(element.size, element.mtime, element.width, element.height)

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
        files = iter_files(root) if files is None else files
        if not self.reachable(root):  # After a scan made apart: unplugged meanwhile.
            self.unplugged.add(root)
            return RefreshResult(unplugged=True)
        if root in self.unplugged:
            self.unplugged.discard(root)
            self._arrived(root)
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
        self.unplugged.discard(root)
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
        trash_prefix = TRASH_DIR_NAME + "/"
        present |= {p for p in known_files(self.engine, volume) if p.startswith(trash_prefix)}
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

    def in_date_order(self, these: list[Element]) -> list[Element]:
        """``these`` (some of its own elements) by date, then name. Most of
        them: taken from its elements kept in date order (sorting 50 000 by
        ``sort_key`` took 78 ms); a few: sorted. Walking every element in
        date order for a search made it twice as slow (the objects lie in
        memory in the order they were made; perf review, 2026-12-19)."""
        if len(these) == len(self._elements):  # All of them (distinct, its own).
            return list(self._elements.in_order())
        if len(these) * 8 < len(self._elements):
            return sorted(these, key=attrgetter("sort_key"))
        wanted = set(map(id, these))
        return [e for e in self._elements.in_order() if id(e) in wanted]

    def get(self, path: Path) -> Element | None:
        return self._elements.get(path)

    def __len__(self) -> int:
        return len(self._elements)

    # -- versions (core/versions): what a file says it was made from ----------

    def original_of(self, element: Element) -> Element | None:
        """The photo a version was made from (« _lzn » of LightZone, « _ps » of
        ours…), looked for beside it, as the version names it; None if it is
        not a version, or its original is not here."""
        name = element.derived_from
        if not name:
            return None
        place = Path(os.path.normpath(element.path.parent.joinpath(*Path(name.replace("\\", "/")).parts)))
        found = self._elements.get(place)
        return found if found is not None and found is not element and found.path != element.path else None

    def versions_of(self, element: Element) -> list[Element]:
        """The versions made from this photo, here now (in their folder's order of names)."""
        folder = element.path.parent
        found = [e for e in self._elements.values()
                 if e.derived_from and e.path.parent == folder and e is not element
                 and self.original_of(e) is element]
        return sorted(found, key=lambda e: e.name)

    def checked(self) -> list[Element]:
        return [self._elements[p] for p in self.selection if p in self._elements]

    def pending_dates(self) -> list[Path]:
        """Photos whose capture date has not been read yet (and can be: not
        those whose disk is unplugged, they wait for it)."""
        if self.unplugged:
            elements = self._elements
            return sorted(p for p in self._pending_dates
                          if p in elements and elements[p].root not in self.unplugged)
        return sorted(self._pending_dates)

    def apply_dates(self, dates: Iterable[tuple]) -> list[Element]:
        """Record what the headers say, read in the background (by
        ``exif.read_header``): (path, capture date) or (path, capture date,
        size as shown[, camera[, derived from]]). Pass them in batches: each call is one index
        transaction."""
        updated, recorded = [], []
        for path, taken_at, *rest in dates:
            self._pending_dates.discard(path)
            element = self._elements.get(path)
            if element is None:
                continue
            width, height = (rest[0] if rest and rest[0] else (None, None))
            camera = rest[1] if len(rest) > 1 else None
            derived = rest[2] if len(rest) > 2 else None
            element = replace(element, taken_at=taken_at, width=width, height=height, camera=camera,
                              derived_from=derived)
            self._elements[path] = element
            updated.append(element)
            recorded.append((path, taken_at, width, height, camera, derived))
        self.dates_read += 1
        if self.index is not None and recorded:
            self.index.set_dates(recorded)
        return updated

    # -- marks (engine) -----------------------------------------------------
    # The rating is the element's (trait Rateable): 0 to 3 stars. It belongs
    # to the element, so it follows it through the trash, a restart, a change
    # of the file's content (docs/05, migration step 2).

    def rating(self, path: Path) -> int | None:
        element = self._elements.get(path)
        if element is None or element.id is None:
            return None
        obj = self.engine.get(element.id)
        return obj.attributes.get("rating") if obj is not None else None

    def rated(self, at_least: int) -> frozenset[Path]:
        """The elements here with at least ``at_least`` stars: one search of
        the universe (an indexed field), for the filter « Note »."""
        ratings, by_id = self._ratings(), self._elements.by_id()
        return frozenset(by_id[i].path for i, r in ratings.items() if r >= at_least and i in by_id)

    def _ratings(self) -> dict[str, int]:
        """Every element rated, with its rating: one search, kept until the
        next operation of the universe (« Note » asks three times; perf
        review, 2026-12-19)."""
        now = self.engine.last_operation()
        if getattr(self, "_rated_at", None) != now:
            self._rated = dict(self.engine.find("Element", [("Rateable.rating", ">=", 1)],
                                                reading="Rateable.rating"))
            self._rated_at = now
        return self._rated

    def stars(self, path: Path) -> int:
        """0 to 3 stars; a higher rating (the POC's ★ was 5, xmp:Rating
        goes to 5) counts as 3."""
        return min(self.rating(path) or 0, STARS)

    def set_stars(self, paths: Iterable[Path], stars: int) -> int | None:
        """Give ``stars`` (0 to 3) to these elements, as one operation of the
        person. Returns the operation (for undo), or None when nothing changed."""
        stars = max(0, min(STARS, stars))
        # Only what is Rateable (a document among the checked photos is skipped).
        rateable = {kind for kind in Kind if "Rateable" in kind_traits(self, kind)}
        paths = [p for p in paths if p in self._elements and self._elements[p].kind in rateable]
        self.ensure_identities(paths)
        changes = [self._elements[p].id for p in paths if self.stars(p) != stars]
        if not changes:
            return None
        name = f"Note : {stars} étoile{'s' if stars > 1 else ''}" if stars else "Retrait de la note"
        with self.engine.operation(name, self.author) as op:
            for element in changes:
                obj = self.engine.get(element)
                self.engine.update(element, {"rating": stars or None}, expected_rev=obj.rev)
        return op

    # The ★ of the Widgets interface: three stars, or none (until ui/ goes).

    def is_favorite(self, path: Path) -> bool:
        return self.stars(path) > 0

    def set_favorite(self, paths: Iterable[Path], favorite: bool) -> int | None:
        return self.set_stars(paths, STARS if favorite else 0)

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
        by_id = self._elements.by_id()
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

    # The trash (docs/05, « Effets externes », migration step 5): moving a
    # file is an external effect of an operation; « in the trash » is a link
    # to the space's Trash; the element keeps its identity, ★, albums and
    # recipe. Its File says where the file physically is (in the trash
    # folder); the link keeps where it came from.

    def trash_of(self, root: Path) -> Trash:
        return self._trashes[root]

    def _trash_container(self) -> str:
        """The space's Trash (a standard container, or created now if the
        registry was changed: inside an operation)."""
        for link in self.engine.links(HOLDS, source=self.engine.space):
            if self.engine.get(link.target).type == "Trash":
                return link.target
        trash = self.engine.create("Trash", {"name": "Corbeille"})
        self.engine.link(HOLDS, self.engine.space, trash)
        return trash

    def _in_trash(self) -> list[tuple[int, str, dict]]:
        """(link, element, attributes) of everything in the trash, every volume."""
        return [(link.id, link.source, link.attributes) for link in self.engine.links(IN_TRASH)]

    def trashed_ids(self) -> set[str]:
        """The identities of the elements in the trash now (core/traits)."""
        return {element for _, element, _ in self._in_trash()}

    def _trash_entry(self, root: Path, attributes: dict) -> TrashEntry:
        return TrashEntry(attributes["entry"], root.joinpath(*attributes["path"].split("/")),
                          self._trashes[root].folder / attributes["stored"],
                          datetime.fromisoformat(attributes["trashed_at"]))

    def _root_of_volume(self, volume: str) -> Path | None:
        return next((r for r, v in self._volumes.items() if v == volume), None)

    def _move_file_record(self, files: dict, from_path: str, to_path: str) -> None:
        """``files``: ``known_files`` of the volume, read once per operation."""
        file = files[from_path].file
        obj = self.engine.get(file)
        self.engine.update(file, {"path": to_path}, expected_rev=obj.rev)

    def trash(self, paths: Iterable[Path]) -> TrashResult:
        """Move files to their volume's trash, as one operation. They leave
        every view but the trash, and the selection."""
        result = TrashResult()
        items = []
        for path in paths:
            root = self.root_of(path)
            if root is None or path not in self._elements:
                result.failed.append((path, "hors des dossiers ouverts"))
            else:
                items.append((path, root))
        if not items:
            return result
        self.ensure_identities([p for p, _ in items])
        effects = [(TRASH_MOVE, "apply", {"volume": self._volumes[root], "path": relative_to(root)(path)})
                   for path, root in items]

        def record(done) -> None:
            trash = self._trash_container()
            files = {v: known_files(self.engine, v) for v in {o.result["volume"] for o in done}}
            for outcome in done:
                path, root = items[outcome.index]
                moved = outcome.result
                self.engine.link(IN_TRASH, self._elements[path].id, trash, moved)
                self._move_file_record(files[moved["volume"]], moved["path"],
                                       f"{TRASH_DIR_NAME}/{moved['stored']}")

        operation, outcomes = self.engine.perform("Mettre à la corbeille", self.author, "human",
                                                  effects, record)
        for outcome in outcomes:
            path, root = items[outcome.index]
            if not outcome.ok:
                result.failed.append((path, outcome.reason))
                continue
            result.entries.append(self._trash_entry(root, outcome.result))
            self._elements.pop(path, None)
            self._pending_dates.discard(path)
            self.selection.set_checked(path, False)
        if result.entries:
            result.operation = operation
            if self.index is not None:
                self.index.remove(e.original for e in result.entries)
        return result

    def restore(self, entries: Iterable[TrashEntry]) -> list[Path]:
        return self.restore_entries(entries).paths

    def restore_entries(self, entries: Iterable[TrashEntry]) -> RestoreResult:
        """Put files back where they were, as one operation, all or nothing
        (never over an existing file)."""
        wanted = {e.id for e in entries}
        found = [(link, element, attributes) for link, element, attributes in self._in_trash()
                 if attributes["entry"] in wanted]
        if len(found) != len(wanted):
            raise TrashError("Élément de corbeille inconnu de la photothèque")
        if not found:
            return RestoreResult()
        effects = [(TRASH_MOVE, "compensate", attributes) for _, _, attributes in found]

        def record(done) -> None:
            files = {v: known_files(self.engine, v) for v in {a["volume"] for _, _, a in found}}
            for outcome in done:
                link, _, attributes = found[outcome.index]
                self.engine.unlink(link)
                self._move_file_record(files[attributes["volume"]],
                                       f"{TRASH_DIR_NAME}/{attributes['stored']}", attributes["path"])

        try:
            operation, _ = self.engine.perform("Restaurer", self.author, "human", effects, record,
                                               all_or_nothing=True)
        except EffectError as error:
            raise TrashError(str(error)) from error
        paths = []
        for _, _, attributes in found:
            root = self._root_of_volume(attributes["volume"])
            path = self._trash_entry(root, attributes).original
            self._elements[path] = make_element(path, root)
            paths.append(path)
        for root in {self._root_of_volume(a["volume"]) for _, _, a in found}:
            self._identify(root)  # The universe kept their identity.
        if self.index is not None:
            self.index.upsert([self._elements[p] for p in paths])
        return RestoreResult(paths, operation)

    def trashed(self) -> list[tuple[TrashEntry, Element]]:
        """Trash content of the volumes that are here, as elements pointing
        at the stored files."""
        items = []
        for _, element_id, attributes in self._in_trash():
            root = self._root_of_volume(attributes["volume"])
            if root is None:
                continue
            entry = self._trash_entry(root, attributes)
            if entry.stored.exists():
                element = replace(make_element(entry.stored, root, name=entry.original.name), id=element_id)
                items.append((entry, element))
        return items

    def trash_count(self) -> int:
        return sum(1 for _, _, a in self._in_trash() if self._root_of_volume(a["volume"]) is not None)

    def empty_trash(self) -> int:
        """« Vider la corbeille »: destructive, irreversible. The UI must
        confirm first. The files are destroyed; their elements and links go
        too (the journal keeps their last state, for history). What is in
        the trash of a volume that is not here stays."""
        found = [(link, element, a) for link, element, a in self._in_trash()
                 if self._root_of_volume(a["volume"]) is not None]
        if not found:
            return 0
        effects = [(TRASH_DESTROY, "apply", {"volume": a["volume"], "entry": a["entry"]})
                   for _, _, a in found]

        def record(done) -> None:
            files = {v: known_files(self.engine, v) for v in {a["volume"] for _, _, a in found}}
            for outcome in done:
                _, element, attributes = found[outcome.index]
                self._destroy_element(element, files[attributes["volume"]][
                    f"{TRASH_DIR_NAME}/{attributes['stored']}"].file)

        _, outcomes = self.engine.perform("Vider la corbeille", self.author, "human", effects, record)
        return sum(1 for o in outcomes if o.ok)

    def _destroy_element(self, element: str, file: str) -> None:
        keys = [self.engine.key(element), self.engine.key(file)]
        for (link,) in self.engine.db.execute(
                "SELECT n FROM link WHERE source IN (?, ?) OR target IN (?, ?)", (*keys, *keys)).fetchall():
            self.engine.unlink(link)
        self.engine.delete(file)
        self.engine.delete(element)

    def undo_operation(self, operation: int, name: str) -> int:
        """Undo (or redo, by undoing an undo) an operation of the engine, then
        bring the session in line: files may have moved."""
        new = self.engine.undo(operation, self.author, name=name)
        if self.engine.effects(new):
            for root in self.roots:
                self._resync(root)
        return new

    def _resync(self, root: Path) -> None:
        """After files moved by an undo: elements whose file went to the trash
        leave, those whose file came back return."""
        volume = self._volumes[root]
        trashed = {element for _, element, a in self._in_trash() if a["volume"] == volume}
        gone = [p for p, e in self._elements.items() if e.root == root and e.id in trashed]
        for path in gone:
            del self._elements[path]
        self._pending_dates.difference_update(gone)
        self.selection.uncheck(gone)
        back = []
        for relative, known in known_files(self.engine, volume).items():
            path = root.joinpath(*relative.split("/"))
            if (not relative.startswith(TRASH_DIR_NAME + "/") and path not in self._elements
                    and known.element not in trashed and path.is_file()):
                self._elements[path] = replace(make_element(path, root), id=known.element)
                back.append(self._elements[path])
        if self.index is not None:
            if gone:
                self.index.remove(gone)
            if back:
                self.index.upsert(back)

    def _take_up_trash(self, root: Path) -> None:
        """Files already in the folder's trash (before migration step 5, or
        put there by another version) get their element and their link, by a
        system operation. A link whose file is not in the trash is a
        divergence: reported, never corrected in silence."""
        volume = self._volumes[root]
        trash = self._trashes[root]
        try:
            entries = [e for e in trash.entries() if e.stored.exists()]
        except TrashError as error:
            self.trash_divergences.append(f"{root.name} : {error}")
            return
        linked = {a["entry"] for _, _, a in self._in_trash() if a["volume"] == volume}
        missing = [e for e in entries if e.id not in linked]
        on_disk = {e.id for e in entries}
        for _, _, a in self._in_trash():
            if a["volume"] == volume and a["entry"] not in on_disk:
                self.trash_divergences.append(f"{root.name} : {a['path']} n'est plus dans la corbeille")
        if not missing:
            return
        relative = relative_to(root)
        known = known_files(self.engine, volume)
        new = [e for e in missing if relative(e.original) not in known]
        if new:
            register(self.engine, volume, [(f"{TRASH_DIR_NAME}/{e.stored.name}", kind_for(e.original).value)
                                           for e in new])
            known = known_files(self.engine, volume)
        with self.engine.operation(f"Reprise de la corbeille : {root.name}", SYSTEM, "system"):
            container = self._trash_container()
            for entry in missing:
                original = relative(entry.original)
                stored = f"{TRASH_DIR_NAME}/{entry.stored.name}"
                if original in known:
                    element = known[original].element
                    self._move_file_record(known, original, stored)
                else:
                    element = known[stored].element
                self.engine.link(IN_TRASH, element, container, {
                    "volume": volume, "path": original, "entry": entry.id, "stored": entry.stored.name,
                    "trashed_at": entry.trashed_at.isoformat()})
