"""The library: opened folders, their elements, the selection and the trash."""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import partial
from operator import attrgetter
from pathlib import Path

from photospaces.engine import (
    EffectError, Engine, Known, current_author, file_at, files_said, forget, known_files, mount_of, mounts,
    rebase, register, say, volume_for,
)
from photospaces.engine.engine import HOLDS, SYSTEM
from photospaces.engine.media import REPRESENTS, STORED_ON

from .folding import fold
from .elements import RAW_EXTENSIONS, SHOT, UNSHOWN, TWIN_EXTENSIONS, VIDEO_EXTENSIONS, Element, Kind, kind_for, make_element
from .photolibrary import memory_universe
from .raw import misread
from .rated import RATEABLE, STARS
from .layouts import LayoutStore
from .tags import Tags
from .best import Best
from .replicas import Replicas
from .episodes import Episodes
from .cameras import Cameras
from .events import EventStore
from .places import PlaceStore
from .things import ThingStore
from .people import PeopleStore
from .collections import CollectionKind, CollectionStore, read_poc_collections
from .containers import ensure_standard
from .edits import EditStore, read_poc_edits
from .index import Index
from .paths import within
from .scan import TRASH_DIR_NAME
from .selection import Selection
from .thumbnails import Stamp
from .access import Access, FolderAccess
from .volumes import Mount, Place, deepest, prefix_of, system_mounts
from .trash import Trash, TrashEntry, TrashError
from .trash_effects import TRASH_DESTROY, TRASH_MOVE, TrashDestroy, TrashMove


FAVORITE = 5  # ★ of the POC: the top rating, read as STARS stars.
FILM_READING = 1  # How films are read; one read otherwise is read again, once (their date: 2026-12-31).
LEAST_COPY = 1000  # Bytes: a smaller file is empty or broken, not a copy.
IN_TRASH = "in_trash"  # Element → the space's Trash, while its file is in a trash folder.


@dataclass
class RefreshResult:
    added: int = 0
    changed: int = 0
    removed: int = 0
    moved: int = 0  # Found elsewhere in the folder (moved, renamed): their identity kept.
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


def _has_entries(folder: Path) -> bool:
    try:
        with os.scandir(folder) as entries:
            return next(entries, None) is not None
    except OSError:
        return False


class _Elements(dict):
    """The elements by path; knows them by identity and in date order too,
    made again only after a change (perf review, 2026-12-19)."""

    def __init__(self) -> None:
        super().__init__()
        self._changed()

    generation = 0  # One more at each change: what is worked out from them kept until then.

    def _changed(self) -> None:
        self.generation += 1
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
            self._by_id, self._shared = {}, {}
            for e in self.values():
                if e.id is not None and self._by_id.setdefault(e.id, e) is not e:
                    self._shared.setdefault(e.id, [self._by_id[e.id]]).append(e)
        return self._by_id

    def shared(self) -> dict[str, list[Element]]:
        """The photos several files represent (core/replicas): their files, by identity."""
        self.by_id()
        return self._shared


class Library:
    """Without an index, everything stays in memory. With one, folders open
    at once from the index and only new or modified files are read again."""

    def __init__(self, index: Index | None = None,
                 engine: Engine | None = None, poc_data: Path | None = None,
                 mounts: Callable[[], list[Mount]] = system_mounts) -> None:
        self.roots: list[Path] = []
        self._away_inside: tuple[str, ...] = ()  # Disks mounted inside opened folders, not here now.
        # What was read of a file before it is read again (changed on disk, or the
        # folder read again: ``reindex``): its capture date and camera. A file that
        # says otherwise now may be another photo under the same name: ``differing``.
        self._before: dict[Path, tuple] = {}
        self.differing: list[Path] = []
        self.selection = Selection()
        self.index = index
        self._elements = _Elements()
        self._trashes: dict[Path, Trash] = {}
        self._pending_dates: set[Path] = set()
        self._outings: tuple = (None, [])
        self._copies_known: tuple[int, dict] = (-1, {})  # The copies of each file (copies).
        self.folders_known: tuple = (None, None)  # The folders as a tree (core/containers.folder_tree).
        self._twins_known: tuple[int, dict, dict] = (-1, {}, {})  # Raw and JPEG of one shot (_twins).
        self._versions_known: tuple[int, dict] = (-1, {})  # The original of each version (original_of).
        self.places_told = 0  # Times a medium said where photos were taken (core/access ``places_told``).
        self.dates_read = 0  # Batches of dates read so far: what is worked out from the dates is kept until the next.
        # The object engine (docs/05), taking over step by step (migration
        # plan). Without one, a universe in memory: one code path everywhere.
        self.engine = engine if engine is not None else memory_universe()
        # Opened folder → how this device reaches it (core/access): its places (the
        # volume of its disk, and of each disk mounted inside it), here or not.
        self.accesses: dict[Path, Access] = {}
        self.reach: Callable[[Path], Access] = FolderAccess  # How a folder opened is reached.
        self._mounts = mounts  # The file systems mounted now (core/volumes.system_mounts).
        self.volume_notes: list[str] = []  # Said once: photos opened twice, kept apart.
        self.author = current_author()  # Who the person's operations are by.
        # Albums and rules, in the universe (migration step 3).
        self.collections = CollectionStore(self.engine, self.author)
        self._comments: tuple[object, dict[str, str]] = (None, {})
        self.layouts = LayoutStore(self.engine, self.author)  # The person's page templates.
        self.people = PeopleStore(self.engine, self.author)  # Who is on the photos (core/people).
        self.things = ThingStore(self.engine, self.author)  # What they show (core/things).
        # The tree of tags, its kinds composed (core/tags); the nodes made before
        # its root go under it, once.
        self.places = PlaceStore(self.engine, self.author)  # Where they were taken (core/places).
        self.events = EventStore(self.engine, self.author)  # What they were taken during (core/events).
        self.tags = Tags(self.engine, [self.people, self.things, self.places, self.events], self.author)
        self.cameras = Cameras(self.engine, self.author)  # Their clocks, as corrected (core/cameras).
        self.replicas = Replicas(self)  # Several files, one photo (core/replicas).
        self.best = Best(self)  # The best photo of a period, « Les meilleures » (core/best).
        self.episodes = Episodes(self)  # A trip, a party, a day at the sea (core/episodes).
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
        """First step of opening: register the folder and show what the universe
        knows of it, without touching the disk. None if the folder is already open."""
        root = Path(folder).resolve()
        if any(root.is_relative_to(r) for r in self.roots):
            return None
        for inner in [r for r in self.roots if r.is_relative_to(root)]:
            self.close_folder(inner)
        self._place(root)
        self._take_up_index(root)
        self._load(root)
        if not self.reachable(root):
            self.accesses[root].away = True
            return root
        self._arrived(root)
        return root

    def _place(self, root: Path) -> None:
        self.roots.append(root)
        self._trashes[root] = Trash(root)
        self.accesses[root] = self.reach(root)
        self._settle(root)

    def show_known(self, folder: Path) -> None:
        """The folder's photos as the universe knows them, its disk as if it were away:
        nothing is read there nor moved (a copy of the universe: photospaces.mcp)."""
        self._place(Path(folder))
        self._load(Path(folder))
        self.accesses[Path(folder)].away = True

    def take_up_sidecars(self, found: Iterable[tuple[Path, dict]]):
        """Our part read in the sidecars beside photos (core/sidecar.ours_beside):
        a recipe the universe never had is taken (written by us on another
        computer, or before the universe was lost), one system operation; one
        that differs from the universe's is not, it is returned to be said
        (another program changed it, or ours waits to be written). Returns
        (the operation or None, the photos that differ)."""
        from .edits import Recipe
        taken, differing = {}, []
        for photo, values in found:
            element = self._elements.get(photo)
            if element is None or element.kind is not Kind.PHOTO or not self.is_readable(element):
                continue
            beside = Recipe.from_list(values.get("recipe") or [])
            here = self.edits.get(photo)
            if beside == here:
                continue
            if not here and not self.ever_edited(element):
                taken[photo] = beside
            else:
                differing.append(photo)
        operation = None
        if taken:
            self.ensure_identities(list(taken))
            operation = self.edits.put(taken, "Retouches reprises des fichiers XMP", SYSTEM, "system")
        return operation, differing

    def ever_edited(self, element: Element) -> bool:
        """The universe said a recipe for it once (taken away since, maybe)."""
        n = self.engine.key(element.id) if element.id else None
        return n is not None and self.engine.db.execute(
            "SELECT 1 FROM event WHERE target = ? AND kind = 'update' AND (json_extract(before, '$.recipe') "
            "IS NOT NULL OR json_extract(after, '$.recipe') IS NOT NULL) LIMIT 1", (n,)).fetchone() is not None

    def reindex(self, root: Path) -> int:
        """Read the folder again, the headers of its photos too (asked by the
        person, or on a doubt): moved files found again (``refresh``), and those
        whose header says another photo than before (``differing``). Returns how
        many photos will be read; the scan and the reading are the caller's."""
        count = 0
        for path, element in self._elements.items():
            if element.root == root and element.kind is Kind.PHOTO and self.is_readable(element):
                if element.taken_at is not None:
                    self._before[path] = (element.taken_at, element.camera)
                self._pending_dates.add(path)
                count += 1
        return count

    def _moved(self, root: Path, gone: list[Element], new: list[Path]) -> list[tuple[Path, Path]]:
        """Files gone from a place and files new elsewhere in the folder, the
        same size and modification time (kept by a move or a rename on a disk):
        the same file. Its element keeps its identity, its work, what was read
        of it; the universe records where it is now (one operation). Only
        unambiguous pairs, the same name first. Returns (before, now)."""
        if not gone or not new:
            return []
        arrived: dict[tuple, list[Path]] = {}
        for path in new:
            e = self._elements[path]
            arrived.setdefault((e.size, e.mtime), []).append(path)
        pairs = []
        for before in gone:
            if before.id is None:
                continue
            candidates = arrived.get((before.size, before.mtime), [])
            named = [p for p in candidates if p.name == before.path.name]
            pick = named if len(named) == 1 else candidates
            if len(pick) == 1:
                pairs.append((before, pick[0]))
                candidates.remove(pick[0])
        if not pairs:
            return []
        with self.engine.operation(f"Fichiers déplacés : {root.name}", SYSTEM, "system"):
            for before, now in pairs:
                place = self.place_of(root, now)
                self._move_file_record(self.file_of(before.path), place.volume, place.relative()(now))
                fingerprint = self.replicas.fingerprints.pop(before.path, None)
                if fingerprint is not None:
                    self.replicas.fingerprints[now] = fingerprint
                self._elements[now] = replace(
                    self._elements[now], id=before.id, taken_at=before.taken_at, width=before.width,
                    height=before.height, camera=before.camera, derived_from=before.derived_from)
                if before.path not in self._pending_dates:
                    self._pending_dates.discard(now)  # Read already: the same file.
        return [(before.path, now) for before, now in pairs]

    def _arrived(self, root: Path) -> None:
        """What waits for the folder's disk to be there."""
        self.engine.recover()  # Effects interrupted on this volume, now that it is here.
        self._take_up_trash(root)
        self._take_up_poc_favorites(root)

    # -- what the files say, kept in the universe (decided 2026-12-28) ----------
    # Size, dates, dimensions, camera, « version of »: read from the file once,
    # kept on its ``File`` (trait ``Read``), so that a folder whose disk is away
    # (a phone, a share, an emptied cache) still shows its photos, searchable,
    # in their albums and episodes. Only forgetting the medium forgets them.

    @staticmethod
    def _said(element: Element, read: bool) -> dict:
        """What the universe keeps of what the element's file says."""
        return {"size": element.size, "mtime": element.mtime, "added": element.added, "read": read,
                "taken": element.taken_at.isoformat() if element.taken_at else None,
                "width": element.width, "height": element.height, "camera": element.camera,
                "derived": element.derived_from,
                "reading": FILM_READING if read and element.kind is Kind.VIDEO else None}

    def _load(self, root: Path) -> None:
        """The folder's elements as the universe knows them, each place on its
        disk (here or not); the files in the trash are the trash's."""
        places = self.accesses[root].places
        for place in places:
            size = len(place.prefix)
            trash = place.prefix + TRASH_DIR_NAME + "/"
            inner = [p.prefix for p in places if p is not place and p.volume == place.volume
                     and len(str(p.path)) > len(str(place.path))]
            for relative, (known, said) in files_said(self.engine, place.volume).items():
                if (relative is None or not relative.startswith(place.prefix) or relative.startswith(trash)
                        or TRASH_DIR_NAME in relative.split("/") or any(relative.startswith(i) for i in inner)):
                    continue
                path = place.path.joinpath(*relative[size:].split("/"))
                if path in self._elements or self.place_of(root, path) is not place:
                    continue
                taken = said.get("taken")
                self._elements[path] = Element(
                    path=path, root=root, name=path.name, kind=kind_for(path), size=said.get("size", 0),
                    mtime=said.get("mtime", 0.0), added=said.get("added", said.get("mtime", 0.0)),
                    taken_at=datetime.fromisoformat(taken) if taken else None, id=known.element,
                    width=said.get("width"), height=said.get("height"), camera=said.get("camera"),
                    derived_from=said.get("derived"))
                if said.get("fingerprint"):
                    self.replicas.fingerprints[path] = said["fingerprint"]
                if not said.get("read") or (path.suffix.lower() in RAW_EXTENSIONS
                                            and misread(said.get("width"), said.get("height"))) or (
                        path.suffix.lower() in VIDEO_EXTENSIONS and said.get("reading") != FILM_READING):
                    self._pending_dates.add(path)

    def _take_up_index(self, root: Path) -> None:
        """Before 2026-12-28, what was read of the files was kept in the index (a
        cache): taken up once per folder for the files the universe knows, so
        that a disk away then still shows its photos as they were read."""
        key = f"index_taken:{root}"
        if self.index is None or self.engine.meta(key):
            return
        said, found = {}, self.index.load(root)
        for place in self.accesses[root].places:
            known = known_files(self.engine, place.volume)
            relative = place.relative()
            for element, read in found:
                if self.place_of(root, element.path) is not place:
                    continue
                entry = known.get(relative(element.path))
                if entry is not None and "mtime" not in (self.engine.get(entry.file).attributes):
                    said[entry.file] = self._said(element, read)
        if said:
            say(self.engine, said, f"Reprise de l'index : {root.name}")
        self.engine.set_meta(key, "done")

    def _say(self, elements: Iterable[Element], name: str) -> None:
        """Keep in the universe what these files say now (those registered:
        the others say it when they are). One system operation, if anything changed."""
        said = {}
        for element in elements:
            file = self.file_of(element.path) if element.id is not None else None
            if file is not None:
                said[file] = self._said(element, element.path not in self._pending_dates)
        if said:
            say(self.engine, said, name)

    @property
    def unplugged(self) -> frozenset[Path]:
        """Opened folders that cannot be reached now (``reachable``): unplugged,
        not empty; their photos are kept, searchable, from what the universe knows."""
        return frozenset(root for root, access in self.accesses.items() if access.away)

    def reachable(self, root: Path) -> bool:
        """Whether the opened folder is there to be read. Not there: missing,
        unreadable, or empty while it is known to hold files (a mount point
        without its disk: an empty folder never makes its photos forgotten)."""
        return self.accesses[root].reachable(
            any(e.root == root for e in self._elements.values()) or bool(self.files_known(root)))

    # -- volumes: each opened folder on the volume of its disk (core/volumes) ---------

    def _settle(self, root: Path) -> None:
        """Where the folder is: its disk, and the disks mounted inside it."""
        now = self._mounts()
        self._recognise_disks(now)
        self.accesses[root].settle(self.engine, now)
        self._away_inside = tuple(away for access in self.accesses.values() for away in access.away_inside)

    def _recognise_disks(self, now: list[Mount]) -> None:
        """The first volumes of the POC were opened folders: their files go
        onto the volume of their disk, once, when it is here. The same file
        known twice (a folder opened, then its parent): the first identity
        stays; the other's work, if any, is kept without a file, and said."""
        for path, old, fs in mounts(self.engine):
            if fs is not None or not _has_entries(path):
                continue
            mount = deepest(path, now)
            if mount is None:
                continue
            new = volume_for(self.engine, mount.path, mount.identity, mount.name)
            prefix = prefix_of(path, mount.path)
            with self.engine.operation(f"Disque reconnu : {path.name or path}", SYSTEM, "system"):
                kept = rebase(self.engine, old, new, prefix)
                for link in self.engine.links(IN_TRASH):
                    if link.attributes.get("volume") == old:
                        self.engine.update_link(link.id, {"volume": new,
                                                          "path": prefix + link.attributes["path"]})
            if kept:
                self.volume_notes.append(
                    f"{path} : {len(kept)} photos connues deux fois ; leur travail est gardé à part")

    def place_of(self, root: Path, path: Path) -> Place:
        return self.accesses[root].place_of(path)

    def where(self, path: Path) -> tuple[str, str] | None:
        """(volume, path on it) of a file inside an opened folder."""
        root = self.root_of(path)
        if root is None:
            return None
        place = self.place_of(root, path)
        return place.volume, place.relative()(path)

    def at(self, volume: str, relative: str) -> Path | None:
        """Where a file of ``volume`` is seen now, if its disk was mounted here."""
        mount = mount_of(self.engine, volume)
        return None if mount is None else mount.joinpath(*relative.split("/"))

    def writing(self, element: Element) -> str:
        """When the universe is written beside this photo: its disk's policy
        (core/sidecar.POLICIES), « off » if never said or the disk unknown."""
        root = element.root
        if root not in self.accesses:
            return "off"
        if self.accesses[root].read_only:
            return "off"
        volume = self.place_of(root, element.path).volume
        obj = self.engine.get(volume)
        return obj.attributes.get("writing", "off") if obj is not None else "off"

    def writing_of_root(self, root: Path) -> str:
        """The policy of the folder's own disk."""
        obj = self.engine.get(self.volume_of(root))
        return obj.attributes.get("writing", "off") if obj is not None else "off"

    def set_writing(self, root: Path, policy: str):
        """The policy of the folder's disk (it holds for every folder on it): an
        operation of the person, undone like any; None if it was already so."""
        volume = self.volume_of(root)
        obj = self.engine.get(volume)
        if obj.attributes.get("writing", "off") == policy:
            return None
        with self.engine.operation(f"Écriture à côté des photos : {obj.attributes.get('name', '')}",
                                   self.author, "human") as op:
            self.engine.update(volume, {"writing": None if policy == "off" else policy}, expected_rev=obj.rev)
        return op

    def files_known(self, root: Path) -> dict[str, Known]:
        """The files the universe knows in the folder (on its own disk), by their
        path in the folder."""
        place = self.accesses[root].own
        size = len(place.prefix)
        return {path[size:]: known for path, known in known_files(self.engine, place.volume).items()
                if path.startswith(place.prefix)}

    def _known_by_place(self, root: Path) -> list[tuple[Place, dict[str, Known]]]:
        """Each place of the folder and the files its volume has there."""
        found = []
        for place in self.accesses[root].places:
            known = known_files(self.engine, place.volume)
            if place.prefix:
                known = {p: k for p, k in known.items() if p.startswith(place.prefix)}
            found.append((place, known))
        return found

    def look_for_disks(self) -> tuple[list[Path], list[Path]]:
        """The opened folders back (to scan again: also when a disk was mounted
        or unmounted inside one) and those gone since the last look (unplugged
        now: kept as they are). Cheap: a look at each, and at the mounts."""
        accesses = self.accesses
        back = [r for r in self.roots if accesses[r].away and self.reachable(r)]
        gone = [r for r in self.roots if not accesses[r].away and accesses[r].gone()]
        for root in gone:
            accesses[root].away = True
        now = self._mounts()
        for root in self.roots:  # A disk mounted or unmounted inside it: read it again.
            if not accesses[root].away and root not in back and accesses[root].changed_inside(now):
                back.append(root)
        return back, gone

    @property
    def anything_away(self) -> bool:
        """Some disk of the opened folders is not here."""
        return bool(self.unplugged or self._away_inside)

    def disk_name(self, element: Element) -> str:
        """What to call the disk an element is on, to say « brancher … »: the
        folder opened, or the disk mounted inside it."""
        access = self.accesses.get(element.root)
        if access is None:
            return element.root.name or str(element.root)
        return access.disk_name(element.path)

    def is_unplugged(self, element: Element) -> bool:
        """The element's disk is not here: its file can't be read."""
        if not self._away_inside and not any(a.away for a in self.accesses.values()):
            return False
        access = self.accesses.get(element.root)
        return access is not None and access.is_away(element.path)

    def is_far(self, element: Element) -> bool:
        """Its file is on a server, not brought here yet (core/access.Access.bring)."""
        access = self.accesses.get(element.root)
        return access is not None and not access.is_here(element.path) and not access.is_away(element.path)

    def is_readable(self, element: Element) -> bool:
        """Its file can be read now, as it is."""
        return not self.is_unplugged(element) and not self.is_far(element)

    @property
    def anything_far(self) -> bool:
        """Some opened folder is on a server."""
        return any(a.read_only for a in self.accesses.values())

    def stamp(self, path: Path) -> Stamp | None:
        """For a file whose disk is unplugged, or not brought here, what the universe knows of it: its
        thumbnail is found in the cache by it (core/thumbnails). None otherwise."""
        if not self.anything_away and not self.anything_far:
            return None
        element = self._elements.get(path)
        if element is None or self.is_readable(element):
            return None
        access = self.accesses[element.root]
        return Stamp(element.size, element.mtime, element.width, element.height,
                     partial(access.picture, path) if self.is_far(element) else None)

    def refresh(
        self,
        root: Path,
        *,
        files: Iterable[tuple[Path, os.stat_result]] | None = None,
        read_dates: bool = False,
    ) -> RefreshResult:
        """Second step: bring the folder in line with the disk.

        ``files`` is the output of the access point's ``files`` (core/access); the UI may compute
        it in a worker thread and pass it here, on the main thread.
        """
        root = Path(root).resolve()
        access = self.accesses[root]
        files = list(access.files()) if files is None else files  # Whole before anything is changed.
        if access.lost or not self.reachable(root):  # After a scan made apart: unplugged meanwhile.
            access.away = True
            return RefreshResult(unplugged=True)
        was_away = access.away
        access.away = False
        self._settle(root)  # Disks inside it may have come or gone.
        if access.away:
            return RefreshResult(unplugged=True)
        if was_away:
            self._arrived(root)
        result = RefreshResult()
        known = {p: e for p, e in self._elements.items() if e.root == root}
        seen: set[Path] = set()
        new: list[Path] = []
        changed: list[Path] = []
        touched: list[Path] = []  # Changed, or read again: what the universe keeps of them too.
        for path, st in files:
            seen.add(path)
            old = known.get(path)
            unchanged = old is not None and old.size == st.st_size and old.mtime == st.st_mtime
            said = access.header(path)  # By the medium itself: its file not read.
            read = read_dates and access.is_here(path)
            if unchanged and not ((read or said is not None) and path in self._pending_dates):
                continue
            if old is not None and not unchanged and old.taken_at is not None:
                self._before.setdefault(path, (old.taken_at, old.camera))
            element = make_element(path, root, stat=st, read_date=read, header=said)
            self._elements[path] = element
            touched.append(path)
            if element.kind in SHOT and not read and said is None:
                self._pending_dates.add(path)
            else:
                self._pending_dates.discard(path)
            if old is None:
                result.added += 1
                new.append(path)
            elif not unchanged:
                result.changed += 1
                changed.append(path)
        if access.places_told():
            self.places_told += 1
        self.replicas.changed(changed)
        gone = [p for p in known if p not in seen and not self.is_unplugged(known[p])]
        moved = self._moved(root, [known[p] for p in gone], new)
        result.moved = len(moved)
        for path in gone:
            del self._elements[path]
        self._pending_dates.difference_update(gone)
        checked = [m for g, m in moved if g in self.selection]
        self.selection.uncheck(gone)
        for path in checked:
            self.selection.set_checked(path, True)
        result.removed = len(gone) - len(moved)
        result.added -= len(moved)
        for path in gone:
            self.replicas.fingerprints.pop(path, None)
        self._sync_identities(root, seen)
        self._say((self._elements[p] for p in touched if p in self._elements), f"Fichiers relus : {root.name}")
        self._take_up_poc_favorites(root)
        self._take_up_poc_album_members(root)
        self._take_up_poc_edits(root)
        return result

    def close_folder(self, root: Path) -> None:
        root = Path(root).resolve()
        self.roots.remove(root)
        del self._trashes[root]
        del self.accesses[root]
        self._away_inside = tuple(away for access in self.accesses.values() for away in access.away_inside)
        gone = [p for p, e in self._elements.items() if e.root == root]
        for path in gone:
            del self._elements[path]
            self.replicas.fingerprints.pop(path, None)
        self._pending_dates.difference_update(gone)
        self.selection.uncheck(gone)

    # -- identities (engine) ------------------------------------------------
    # Every file of an opened folder is represented by an element of the
    # universe; the folder is its volume (docs/05, migration step 1).

    def volume_of(self, root: Path) -> str:
        """The volume of the folder's own disk."""
        return self.accesses[root].volume

    def _identify(self, root: Path) -> None:
        """Give each element of the folder the identity the universe knows."""
        by_place = [(place, place.relative(), known) for place, known in self._known_by_place(root)]
        for path, element in list(self._elements.items()):
            if element.root != root:
                continue
            place, relative, known = next(b for b in by_place if len(by_place) == 1 or b[0].contains(path))
            entry = known.get(relative(path))
            identity = entry.element if entry is not None else None
            if element.id != identity:
                self._elements[path] = replace(element, id=identity)

    def _sync_identities(self, root: Path, seen: set[Path]) -> None:
        """After a refresh: files the universe knows but the disk no longer
        has are forgotten (an element the user worked on is kept). Files
        in the folder's trash are still the user's: they stay known."""
        for place, known in self._known_by_place(root):
            if place.away:  # Its disk is not here: nothing is known to be gone.
                continue
            relative = place.relative()
            present = {relative(p) for p in seen if place.contains(p)}
            inner = [p.prefix for p in self.accesses[root].places if p is not place and p.volume == place.volume
                     and len(str(p.path)) > len(str(place.path))]
            trash_prefix = place.prefix + TRASH_DIR_NAME + "/"
            vanished = [p for p in known if p not in present and not p.startswith(trash_prefix)
                        and not any(p.startswith(i) for i in inner)]
            if vanished:
                forget(self.engine, place.volume, vanished)
        self._identify(root)

    def file_of(self, path: Path) -> str | None:
        """The universe's ``File`` of a file of an opened folder."""
        where = self.where(path)
        return file_at(self.engine, *where) if where is not None else None

    def shared(self) -> dict[str, list[Element]]:
        """The photos here by several files (core/replicas): their files, by identity."""
        return self._elements.shared()

    def files_of(self, ids: Iterable[str]) -> list[Element]:
        """Every file here of these photos, in order (``elements_of``: one of each)."""
        by_id, shared = self._elements.by_id(), self._elements.shared()
        return [e for i in ids if i in by_id for e in shared.get(i, (by_id[i],))]

    def identities_became(self, now: dict[str, str]) -> None:
        """Photos made one (core/replicas): each identity gone → the one it is now."""
        by_id = {i: self._elements.shared().get(i, [e]) for i, e in self._elements.by_id().items() if i in now}
        for i, files in by_id.items():
            for e in files:
                self._elements[e.path] = replace(e, id=now[i])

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
        """The files get their elements in the universe: one operation a disk."""
        by_place: dict[Place, list[Path]] = {}
        for path in paths:
            by_place.setdefault(self.place_of(root, path), []).append(path)
        for place, some in by_place.items():
            relative = place.relative()
            created = register(self.engine, place.volume,
                               [(relative(p), self._elements[p].kind.value,
                                 self._said(self._elements[p], p not in self._pending_dates)) for p in some])
            for path in some:
                self._elements[path] = replace(self._elements[path], id=created[relative(path)])

    def pending_identities(self, root: Path) -> list[Path]:
        """Files of the folder without an identity yet (by their text: Path's order is ten times slower)."""
        return sorted((p for p, e in self._elements.items() if e.id is None and e.root == root), key=str)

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
        generation, known = self._versions_known
        if generation != self._elements.generation:  # Every view asks it of each version.
            known = {}
            self._versions_known = (self._elements.generation, known)
        if element.path not in known:
            place = Path(os.path.normpath(element.path.parent.joinpath(*Path(name.replace("\\", "/")).parts)))
            found = self._elements.get(place)
            known[element.path] = (found if found is not None and found is not element
                                   and found.path != element.path else None)
        return known[element.path]

    def _twins(self) -> tuple[dict, dict]:
        """Shots a camera wrote twice, raw and JPEG (or HEIC), same folder, same
        name: the raw of each picture, the picture of each raw (by path)."""
        generation, raws, pictures = self._twins_known
        if generation != self._elements.generation:
            raws, pictures = {}, {}
            found = {(e.folder_text, e.path.stem.lower()): e for e in self._elements.values()
                     if e.extension in RAW_EXTENSIONS}
            if found:
                folders = {folder for folder, _ in found}
                for e in self._elements.values():
                    if e.extension in TWIN_EXTENSIONS and e.folder_text in folders:
                        raw = found.get((e.folder_text, e.path.stem.lower()))
                        if raw is not None:
                            raws[e.path] = raw
                            pictures.setdefault(raw.path, e)
            self._twins_known = (self._elements.generation, raws, pictures)
        return raws, pictures

    def copies(self) -> dict[str, tuple[Element, ...]]:
        """The photos and videos here several times: each one's id → all the
        copies of its file, it included, by path. The same file as far as its
        size and all its header say (day to the second, dimensions, camera);
        its name too where the header says too little (no date, a raw file:
        those of a burst weigh the same). Enough to show them once; the files of
        one photo (``shared``) are known by their content (core/replicas)."""
        generation, known = self._copies_known
        if generation != self._elements.generation:
            known = {}
            shot = [e for e in self._elements.values() if e.kind in SHOT and e.size >= LEAST_COPY and e.id is not None]
            sizes = Counter(e.size for e in shot)
            same: dict[tuple, list[Element]] = {}
            for e in shot:
                if sizes[e.size] > 1:
                    name = e.name.lower() if e.taken_at is None or e.extension in RAW_EXTENSIONS else None
                    same.setdefault((e.size, name, e.taken_at, e.width, e.height, e.camera), []).append(e)
            shared = self._elements.shared()
            for these in [*same.values(), *shared.values()]:
                if len(these) > 1 and these[0].id not in known:
                    group = tuple(sorted(these, key=lambda e: str(e.path)))
                    known.update((e.id, group) for e in group)
            self._copies_known = (self._elements.generation, known)
        return known

    def raw_of(self, element: Element) -> Element | None:
        """The raw file of the same shot, beside this picture."""
        return self._twins()[0].get(element.path)

    def picture_of(self, element: Element) -> Element | None:
        """The picture the camera wrote beside this raw file."""
        return self._twins()[1].get(element.path)

    @property
    def generation(self) -> int:
        """One more at each change of the elements: what is worked out from
        them is kept until then."""
        return self._elements.generation

    def outings(self) -> list:
        """The outings of all the photos and videos (core/outings), kept until
        the elements or a camera's clock change: places and events propose from them."""
        from .outings import outings
        offsets = self.cameras.offsets()
        state = (self._elements.generation, tuple(sorted(offsets.items())))
        if self._outings[0] != state:
            photos = [e for e in self._elements.values()
                      if e.taken_at is not None and e.kind in SHOT]
            self._outings = (state, outings(photos, offsets))
        return self._outings[1]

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
        those whose disk is unplugged or that are on a server, they wait for it)."""
        if self.anything_away or self.anything_far:
            elements = self._elements
            return sorted(p for p in self._pending_dates if p in elements and self.is_readable(elements[p]))
        return sorted(self._pending_dates)

    def apply_dates(self, dates: Iterable[tuple]) -> list[Element]:
        """Record what the headers say, read in the background (by
        ``exif.read_header``): (path, capture date) or (path, capture date,
        size as shown[, camera[, derived from]]). Pass them in batches: each call is one
        operation of the universe, which keeps them (``_say``)."""
        updated = []
        for path, taken_at, *rest in dates:
            self._pending_dates.discard(path)
            element = self._elements.get(path)
            if element is None:
                continue
            width, height = (rest[0] if rest and rest[0] else UNSHOWN if element.kind is Kind.VIDEO else (None, None))
            camera = rest[1] if len(rest) > 1 else None
            derived = rest[2] if len(rest) > 2 else None
            before = self._before.pop(path, None)
            if before is not None and (before[0] != taken_at or (before[1] and camera and before[1] != camera)):
                self.differing.append(path)
            element = replace(element, taken_at=taken_at, width=width, height=height, camera=camera,
                              derived_from=derived)
            self._elements[path] = element
            updated.append(element)
        self.dates_read += 1
        self._say(updated, "Dates lues")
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
        return frozenset(e.path for e in self.files_of(i for i, r in self.ratings().items() if r >= at_least))

    def comments(self) -> dict[str, str]:
        """Every element commented, with its comment folded: one search, kept until the
        next operation (the filter « Commentaire » asks at each letter)."""
        now = self.engine.last_operation()
        if self._comments[0] != now:
            self._comments = (now, {i: fold(c) for i, c in self.engine.having("Element", "comment")})
        return self._comments[1]

    def ratings(self) -> dict[str, int]:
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
        return RATEABLE.stars(self.rating(path))

    def set_stars(self, paths: Iterable[Path], stars: int) -> int | None:
        """Give ``stars`` (0 to 3) to these elements, as one operation of the
        person. Returns the operation (for undo), or None when nothing changed."""
        return RATEABLE.rate(self, self.ids_of(paths), stars).operation

    # The ★ of the first POC: three stars, or none.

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
                self.collections.append(poc.id, members)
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
        """The photos of these files, in order, each once (registered now if need be)."""
        paths = [p for p in paths if p in self._elements]
        self.ensure_identities(paths)
        return list(dict.fromkeys(self._elements[p].id for p in paths))

    def elements_of(self, ids: Iterable[str]) -> list[Element]:
        """The elements with these identities, in order, that are here now
        (in an opened folder, not in the trash); of several files of one
        photo, the first on a disk that is here (on a server: if no other)."""
        by_id, shared = self._elements.by_id(), self._elements.shared()
        if not shared or not (self.anything_away or self.anything_far):
            return [by_id[i] for i in ids if i in by_id]
        return [min(shared[i], key=lambda e: 2 if self.is_unplugged(e) else self.is_far(e)) if i in shared else by_id[i]
                for i in ids if i in by_id]

    def _take_up_poc_favorites(self, root: Path) -> None:
        """The POC kept ★ in the index (a cache). Taken up once per folder by
        a system operation; the index is not read for them again, nor erased."""
        key = f"poc_favorites_taken:{root}"
        if self.index is None or self.engine.meta(key) or not any(e.root == root for e in self._elements.values()):
            return  # Not yet read (the universe does not know it): taken up after the scan (``refresh``).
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

    @staticmethod
    def is_trashed(element: Element) -> bool:
        """This file is in a trash (another of the same photo may be in its place)."""
        return TRASH_DIR_NAME in element.path.parts

    def _trash_entry(self, root: Path, attributes: dict) -> TrashEntry:
        return TrashEntry(attributes["entry"], self.at(attributes["volume"], attributes["path"]),
                          self._trashes[root].folder / attributes["stored"],
                          datetime.fromisoformat(attributes["trashed_at"]))

    def _root_of_trashed(self, attributes: dict) -> Path | None:
        """The opened folder whose trash holds it, if its disk is here."""
        original = self.at(attributes["volume"], attributes["path"])
        root = self.root_of(original) if original is not None else None
        return None if root is None or root in self.unplugged else root

    def _trash_place(self, root: Path, stored: str) -> tuple[str, str]:
        """(volume, path) of a file in the folder's trash: on the folder's own disk."""
        place = self.accesses[root].own
        return place.volume, f"{place.prefix}{TRASH_DIR_NAME}/{stored}"

    def _file_in_trash(self, root: Path, stored: str) -> str:
        return file_at(self.engine, *self._trash_place(root, stored))

    def _move_file_record(self, file: str, volume: str, path: str) -> None:
        """The file is now at ``path`` on ``volume`` (into a trash on another disk)."""
        obj = self.engine.get(file)
        self.engine.update(file, {"path": path}, expected_rev=obj.rev)
        links = self.engine.links(STORED_ON, source=file)
        if [link.target for link in links] != [volume]:
            for link in links:
                self.engine.unlink(link.id)
            self.engine.link(STORED_ON, file, volume)

    def trash(self, paths: Iterable[Path]) -> TrashResult:
        """Move files to their volume's trash, as one operation. They leave
        every view but the trash, and the selection."""
        result = TrashResult()
        items = []
        for path in paths:
            root = self.root_of(path)
            if root is None or path not in self._elements:
                result.failed.append((path, "hors des dossiers ouverts"))
            elif self.accesses[root].read_only:
                result.failed.append((path, f"est sur {self.accesses[root].disk_name(path)} : la photothèque n'y change rien"))
            else:
                items.append((path, root))
        if not items:
            return result
        self.ensure_identities([p for p, _ in items])
        effects = [(TRASH_MOVE, "apply", dict(zip(("volume", "path"), self.where(path))))
                   for path, root in items]

        def record(done) -> None:
            trash = self._trash_container()
            for outcome in done:
                path, root = items[outcome.index]
                moved = outcome.result
                file = self.file_of(path)
                self.engine.link(IN_TRASH, self._elements[path].id, trash, moved)
                self._move_file_record(file, *self._trash_place(root, moved["stored"]))

        operation, outcomes = self.engine.perform("Mettre à la corbeille", self.author, "human",
                                                  effects, record)
        for outcome in outcomes:
            path, root = items[outcome.index]
            if not outcome.ok:
                result.failed.append((path, outcome.reason))
                continue
            result.entries.append(self._trash_entry(root, outcome.result))
            self._elements.pop(path, None)
            self.replicas.fingerprints.pop(path, None)
            self._pending_dates.discard(path)
            self.selection.set_checked(path, False)
        if result.entries:
            result.operation = operation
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
            for outcome in done:
                link, element, attributes = found[outcome.index]
                self.engine.unlink(link)
                file = self._file_in_trash(self._root_of_trashed(attributes), attributes["stored"])
                self._move_file_record(file, attributes["volume"], attributes["path"])

        try:
            operation, _ = self.engine.perform("Restaurer", self.author, "human", effects, record,
                                               all_or_nothing=True)
        except EffectError as error:
            raise TrashError(str(error)) from error
        paths = []
        for _, _, attributes in found:
            root = self._root_of_trashed(attributes)
            path = self._trash_entry(root, attributes).original
            self._elements[path] = make_element(path, root)
            paths.append(path)
        for root in {self._root_of_trashed(a) for _, _, a in found}:
            self._identify(root)  # The universe kept their identity, and what they say.
        return RestoreResult(paths, operation)

    def trashed(self) -> list[tuple[TrashEntry, Element]]:
        """Trash content of the volumes that are here, as elements pointing
        at the stored files."""
        items = []
        for _, element_id, attributes in self._in_trash():
            root = self._root_of_trashed(attributes)
            if root is None:
                continue
            entry = self._trash_entry(root, attributes)
            if entry.stored.exists():
                element = replace(make_element(entry.stored, root, name=entry.original.name), id=element_id)
                items.append((entry, element))
        return items

    def trash_count(self) -> int:
        return sum(1 for _, _, a in self._in_trash() if self._root_of_trashed(a) is not None)

    def empty_trash(self) -> int:
        """« Vider la corbeille »: destructive, irreversible. The UI must
        confirm first. The files are destroyed; their elements and links go
        too (the journal keeps their last state, for history). What is in
        the trash of a volume that is not here stays."""
        found = [(link, element, a) for link, element, a in self._in_trash()
                 if self._root_of_trashed(a) is not None]
        if not found:
            return 0
        effects = [(TRASH_DESTROY, "apply", {"volume": a["volume"], "path": a["path"], "entry": a["entry"]})
                   for _, _, a in found]

        def record(done) -> None:
            for outcome in done:
                link, element, attributes = found[outcome.index]
                file = self._file_in_trash(self._root_of_trashed(attributes), attributes["stored"])
                self._destroy_element(element, file, link)

        _, outcomes = self.engine.perform("Vider la corbeille", self.author, "human", effects, record)
        return sum(1 for o in outcomes if o.ok)

    def _destroy_element(self, element: str, file: str, in_trash: int) -> None:
        """The file destroyed, and its photo with it unless another file represents it."""
        if len(self.engine.links(REPRESENTS, target=element)) > 1:
            self.engine.unlink(in_trash)
            for link in self.engine.links(REPRESENTS, source=file) + self.engine.links(STORED_ON, source=file):
                self.engine.unlink(link.id)
            self.engine.delete(file)
            return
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
        trashed = {self.at(a["volume"], a["path"]) for _, _, a in self._in_trash()}  # Where they were.
        gone = [p for p, e in self._elements.items() if e.root == root and p in trashed]
        for path in gone:
            del self._elements[path]
        self._pending_dates.difference_update(gone)
        self.selection.uncheck(gone)
        back = []
        for place, known_here in self._known_by_place(root):
            if place.away:
                continue
            size, trash = len(place.prefix), place.prefix + TRASH_DIR_NAME + "/"
            for relative, known in known_here.items():
                path = place.path.joinpath(*relative[size:].split("/"))
                if (not relative.startswith(trash) and path not in self._elements
                        and path not in trashed and TRASH_DIR_NAME not in path.parts and place is self.place_of(root, path)
                        and path.is_file()):
                    self._elements[path] = replace(make_element(path, root), id=known.element)
                    back.append(self._elements[path])

    def _take_up_trash(self, root: Path) -> None:
        """Files already in the folder's trash (before migration step 5, or
        put there by another version) get their element and their link, by a
        system operation. A link whose file is not in the trash is a
        divergence: reported, never corrected in silence."""
        trash = self._trashes[root]
        try:
            entries = [e for e in trash.entries() if e.stored.exists()]
        except TrashError as error:
            self.trash_divergences.append(f"{root.name} : {error}")
            return
        inside = within(root)
        mine = [a for _, _, a in self._in_trash()
                if (lambda at: at is not None and inside(at))(self.at(a["volume"], a["path"]))]
        linked = {a["entry"] for a in mine}
        missing = [e for e in entries if e.id not in linked]
        on_disk = {e.id for e in entries}
        for a in mine:
            if a["entry"] not in on_disk:
                where = self.at(a["volume"], a["path"]).relative_to(root).as_posix()
                self.trash_divergences.append(f"{root.name} : {where} n'est plus dans la corbeille")
        if not missing:
            return
        places = {e.id: (self.where(e.original), self._trash_place(root, e.stored.name)) for e in missing}
        known = {v: known_files(self.engine, v) for pair in places.values() for v, _ in pair}
        new: dict[str, list] = {}
        for entry in missing:
            (volume, original), (trash_volume, stored) = places[entry.id]
            if original not in known[volume]:
                new.setdefault(trash_volume, []).append((stored, kind_for(entry.original).value))
        for trash_volume, items in new.items():
            register(self.engine, trash_volume, items)
            known[trash_volume] = known_files(self.engine, trash_volume)
        with self.engine.operation(f"Reprise de la corbeille : {root.name}", SYSTEM, "system"):
            container = self._trash_container()
            for entry in missing:
                (volume, original), (trash_volume, stored) = places[entry.id]
                if original in known[volume]:
                    element = known[volume][original].element
                    self._move_file_record(known[volume][original].file, trash_volume, stored)
                else:
                    element = known[trash_volume][stored].element
                self.engine.link(IN_TRASH, element, container, {
                    "volume": volume, "path": original, "entry": entry.id, "stored": entry.stored.name,
                    "trashed_at": entry.trashed_at.isoformat()})
