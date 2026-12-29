"""One photo, several files (decided 2026-12-29, docs/05 « Une photo, ses fichiers »).

A photo is one object whatever files represent it: the same file in two folders
of a disk, its backup on another disk. The universe says it the way it always
could: several ``File`` with the link ``represents`` to one element. What is
said of the photo (stars, people, places, albums, its recipe) is then said once.

Which files are the same: their whole content (``Fingerprinter``), read in the
background for those that look the same (``Library.copies``: size and header),
kept on the ``File`` (``Stored.fingerprint``) until the file changes. Never
guessed: what is only alike is shown together, not made one.

Made one (``Replicas.unite``), a system operation of the journal, nothing on
the disk: the work of each is kept, put together. Those whose work disagrees
(two recipes, two names on one face, two places) stay two photos
(``disagreeing``): the person's word is not chosen for her. A file changed
since is another photo again (``Replicas.changed``), with a copy of the work.

No Qt.
"""

from __future__ import annotations

import filecmp
import hashlib
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from itertools import groupby
from pathlib import Path
from typing import TYPE_CHECKING

from photospaces.engine import Link, file_at, say
from photospaces.engine.engine import SYSTEM
from photospaces.engine.media import REPRESENTS

from .collections import CONTAINS
from .elements import SHOT, Element
from .people import TAGGED, UNIDENTIFIED, overlap
from .scan import companions_of
from .views import BaseSource

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library

REJECTED = "rejected"
SAID = (TAGGED, REJECTED, UNIDENTIFIED)  # What is said of what a photo shows.
SAME_REGION = 0.4  # As core/naming.COVERS: two boxes of one face.
BLOCK = 1 << 20
# A folder where files only pass, by its name: a card emptied, a camera's own, a trial (« aisne » is kept, not « sd »).
PASSING = re.compile(r"(sd|carte|dcim|new|nouveau( dossier)?|new folder|tmp|temp|test|copie|copy|vrac)[ _-]*\d*"
                     r"|\d{3}[a-z_0-9]{5}", re.IGNORECASE)


class Fingerprinter:
    """The content of a file as a short text; in a worker thread. ``before()``:
    called before each file (what is on screen is read first)."""

    def __init__(self, before=None) -> None:
        self.before = before
        self.cancelled = False

    def __call__(self, path: Path) -> tuple[str, int, float] | None:
        """(fingerprint, size, modification time), None if it cannot be read
        whole, changed meanwhile, or was stopped."""
        if self.before is not None:
            self.before()
        try:
            stat = path.stat()
            found = hashlib.blake2b(digest_size=32)
            with open(path, "rb") as file:
                while block := file.read(BLOCK):
                    if self.cancelled:
                        return None
                    found.update(block)
            after = path.stat()
        except OSError:
            return None
        if (after.st_size, after.st_mtime) != (stat.st_size, stat.st_mtime):
            return None
        return f"blake2b:{found.hexdigest()}", stat.st_size, stat.st_mtime


class Replicas:
    """The files of the library's photos: which are the same."""

    def __init__(self, library: Library) -> None:
        self.library = library
        self.fingerprints: dict[Path, str] = {}  # Of the files as they are now.
        self.unread: set[Path] = set()  # Not to try again before the next start.
        self.disagreeing: set[str] = set()  # Photos of one content kept apart (ids).
        self._spares = (-1, [])

    # -- fingerprints ------------------------------------------------------------

    def pending(self) -> list[Path]:
        """The files to read whole: alike another of the library, here, not read yet."""
        library = self.library
        found = {e.path for group in library.copies().values() for e in group
                 if e.path not in self.fingerprints and e.path not in self.unread and not library.is_unplugged(e)}
        return sorted(found, key=str)  # Folder by folder: a disk reads them quicker.

    def apply(self, results: Iterable[tuple[Path, tuple | None]]) -> None:
        """What was read (on the main thread), kept in the universe."""
        said = {}
        for path, found in results:
            element = self.library.get(path)
            if found is None or element is None or element.id is None:
                self.unread.add(path)
                continue
            fingerprint, size, mtime = found
            if (size, mtime) != (element.size, element.mtime):  # Changed since the scan: after the next one.
                continue
            self.fingerprints[path] = fingerprint
            said[self.library.file_of(path)] = {"fingerprint": fingerprint}
        if said:
            say(self.library.engine, said, "Contenu des fichiers lu")

    def changed(self, paths: Iterable[Path]) -> None:
        """Files changed on the disk: their content is to read again; one that
        was a replica is a photo of its own, with a copy of what was said."""
        library, engine = self.library, self.library.engine
        todo = []
        for path in paths:
            self.unread.discard(path)
            if self.fingerprints.pop(path, None) is not None:
                file = library.file_of(path)
                if file is not None:
                    todo.append(file)
        if not todo:
            return
        with engine.operation("Fichiers changés", SYSTEM, "system"):
            for file in todo:
                engine.update(file, {"fingerprint": None}, expected_rev=engine.get(file).rev)
                link = engine.links(REPRESENTS, source=file)[0]
                if len(engine.links(REPRESENTS, target=link.target)) < 2:
                    continue
                before = engine.get(link.target)
                own = engine.create(before.type, dict(before.attributes))
                for said in engine.links_from(SAID, [before.id]):
                    engine.link(said.nature, own, said.target, dict(said.attributes))
                engine.unlink(link.id)
                engine.link(REPRESENTS, file, own)

    # -- one photo ---------------------------------------------------------------

    def alike(self) -> list[list[Element]]:
        """The files of one content that are still several photos."""
        same: dict[tuple, list[Element]] = {}
        for path, fingerprint in self.fingerprints.items():
            element = self.library.get(path)
            if element is not None and element.id is not None and element.kind in SHOT:
                same.setdefault((fingerprint, element.kind), []).append(element)
        found = []
        for these in same.values():
            ids = {e.id for e in these}
            if len(ids) > 1 and not ids <= self.disagreeing:
                found.append(these)
        return found

    def unite(self, groups: list[list[Element]] | None = None, everything: bool = True) -> int:
        """Make one photo of each group of files of one content (``alike``; the
        controller gives them by batches), in one operation. ``everything``
        False: only those nothing was said of go into another, since the steps
        the person can still undo speak of the others. How many photos went
        into another."""
        library, now = self.library, {}
        todo = []
        for group in groups if groups is not None else self.alike():
            there = [library.get(e.path) for e in group if e.path in self.fingerprints]  # As they are by now.
            chosen = self._to_unite([e for e in there if e is not None and e.id is not None], everything)
            if chosen is not None:
                todo.append(chosen)
        if not todo:
            return 0
        places = library.places.located()  # Read once: every link made or undone would have it read again.
        with library.engine.operation("Photos en plusieurs exemplaires", SYSTEM, "system"):
            for keep, others in todo:
                for other in others:
                    if self._disagree(keep, other, places):
                        self.disagreeing |= {keep, other}
                    else:
                        self._merge(keep, other)
                        now[other] = keep
        library.identities_became(now)
        return len(now)

    def _to_unite(self, group: list[Element], everything: bool) -> tuple[str, list[str]] | None:
        """The identity kept (the most said of, then the oldest) and those that go into it."""
        key = self.library.engine.key
        ids = {e.id for e in group}
        if len(ids) < 2:
            return None
        keep, *others = sorted(ids, key=lambda i: (-self._work(i), key(i)))
        others = [i for i in others if everything or not self._work(i)]
        return (keep, others) if others else None

    def _links(self, element: str) -> list[Link]:
        """Every link of an element but its files'."""
        engine = self.library.engine
        n = engine.key(element)
        natures = [nature for (nature,) in engine.db.execute(
            "SELECT DISTINCT nature FROM link WHERE source = ? UNION SELECT DISTINCT nature FROM link "
            "WHERE target = ?", (n, n)) if nature != REPRESENTS]
        return [link for nature in natures
                for link in engine.links(nature, source=element) + engine.links(nature, target=element)]

    def _work(self, element: str) -> int:
        """How much is said of it."""
        return len(self.library.engine.get(element).attributes) + len(self._links(element))

    def _disagree(self, keep: str, other: str, places: dict) -> bool:
        """Two words of the person that cannot both stand."""
        engine = self.library.engine
        mine, its = engine.get(keep).attributes, engine.get(other).attributes
        if any(k != "rating" and mine.get(k, v) != v for k, v in its.items()):
            return True
        if places.get(keep, places.get(other)) != places.get(other, places.get(keep)):
            return True
        for a in engine.links_from(SAID, [keep]):
            for b in engine.links_from(SAID, [other]):
                here, there = a.attributes.get("region"), b.attributes.get("region")
                if not here or not there:
                    if a.target == b.target and {a.nature, b.nature} == {TAGGED, REJECTED}:
                        return True
                    continue
                if overlap(here, there) < SAME_REGION:
                    continue
                if a.nature == b.nature == TAGGED and a.target != b.target:
                    return True
                if a.target == b.target and {a.nature, b.nature} == {TAGGED, REJECTED}:
                    return True
        return False

    def _merge(self, keep: str, other: str) -> None:
        """``other``'s files and all that is said of it go to ``keep``."""
        engine = self.library.engine
        kept = engine.get(keep)
        more = {k: v for k, v in engine.get(other).attributes.items()
                if k not in kept.attributes or (k == "rating" and v > kept.attributes[k])}
        if more:
            engine.update(keep, more, expected_rev=kept.rev)
        for link in engine.links(REPRESENTS, target=other):
            engine.unlink(link.id)
            engine.link(REPRESENTS, link.source, keep)
        said = self._links(keep)
        for link in self._links(other):
            engine.unlink(link.id)
            source, target = (keep, link.target) if link.source == other else (link.source, keep)
            twin = next((s for s in said if self._same(s, link, source, target)), None)
            if twin is None:
                engine.link(link.nature, source, target, dict(link.attributes))
            elif link.nature == CONTAINS and link.attributes.get("caption") and not twin.attributes.get("caption"):
                engine.update_link(twin.id, {"caption": link.attributes["caption"]})
        engine.delete(other)

    @staticmethod
    def _same(a: Link, b: Link, source: str, target: str) -> bool:
        """``b``, once from ``source`` to ``target``, says what ``a`` says."""
        if (a.nature, a.source, a.target) != (b.nature, source, target):
            return False
        if a.nature not in SAID:
            return a.nature == CONTAINS  # Once in an album; the trash holds each file.
        here, there = a.attributes.get("region"), b.attributes.get("region")
        return here == there or bool(here and there and overlap(here, there) >= SAME_REGION)

    # -- too many on one disk -----------------------------------------------------

    def spares(self) -> list[tuple[Element, Element]]:
        """The files a disk could do without: (the file, the one of the same
        photo kept on the same disk). Of certain content only; a backup on
        another disk is none. Kept: beside its version, its original or its raw
        file, else in a folder whose name says something (``PASSING``), else in
        the fuller one (so that a folder copied goes whole)."""
        library = self.library
        if self._spares[0] != library.generation:
            found, folders = [], None
            for files in library.shared().values():
                by_disk: dict[str, list[Element]] = {}
                for e in files:
                    if e.path in self.fingerprints:
                        by_disk.setdefault(library.place_of(e.root, e.path).volume, []).append(e)
                for these in by_disk.values():
                    if len(these) < 2:
                        continue
                    if folders is None:
                        folders = Counter(e.folder_text for e in library.elements())
                    keep = min(these, key=lambda e: (not self._paired(e), bool(PASSING.fullmatch(e.path.parent.name)),
                                                  -folders[e.folder_text], str(e.path)))
                    found += [(e, keep) for e in these if e is not keep]
            self._spares = (library.generation, found)
        return self._spares[1]

    def _paired(self, e: Element) -> bool:
        library = self.library
        return (library.original_of(e) is not None or library.raw_of(e) is not None
                or library.picture_of(e) is not None)


def _own_settings(file: Element, kept: Element) -> bool:
    """Another program keeps something beside this file (XMP, ART…) that is not
    beside the one kept: thrown away with it, that would be lost."""
    for beside in companions_of(file.path):
        there = kept.path.parent / beside.name
        if kept.name != file.name or not there.is_file() or not filecmp.cmp(beside, there, shallow=False):
            return True
    return False


def _named(e: Element) -> str:
    """Its folder from the opened one: « Equimouv/2016-Evry »."""
    folder = e.path.parent
    return e.root.name if folder == e.root else folder.relative_to(e.root).as_posix()


@dataclass(frozen=True)
class SparesSource(BaseSource):
    """« Copies en trop »: the files a disk has twice (``Replicas.spares``), by
    folder, each band saying where the one kept is. Thrown away, the photo
    stays, with all that is said of it."""

    label: str = "Copies en trop"
    key = "spares"
    keeps_order = True  # By folder.
    by_episodes = False
    stacked = False  # Its members are the copies themselves.
    memo: dict = field(default_factory=dict, compare=False, repr=False)  # Each file's band, for ``groups``.

    def empty_text(self, library: Library) -> str:
        return "Aucune photo n'est deux fois sur le même disque."

    def as_rule(self, library: Library, query) -> None:
        return None

    def elements(self, library: Library) -> list[Element]:
        self.memo.clear()
        spares = library.replicas.spares()
        for e, kept in spares:
            own = not library.is_unplugged(e) and _own_settings(e, kept)
            self.memo[e.path] = (own, _named(e), _named(kept), e.folder_text == kept.folder_text)
        return sorted((e for e, _ in spares), key=lambda e: (self.memo[e.path], e.sort_key))

    def groups(self, members: list) -> list[Group]:
        from .attributes import Group

        def say(value):
            own, folder, kept, same = value
            return None, (f"{folder} · " + ("deux fois dans ce dossier" if same else f"aussi dans {kept}")
                          + (" · avec ses propres réglages (XMP…)" if own else ""))
        return [Group(value, list(run), say) for value, run in groupby(members, key=lambda e: self.memo[e.path])]


__all__ = ["Fingerprinter", "Replicas", "SparesSource"]
