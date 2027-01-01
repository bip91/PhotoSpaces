"""Photos brought in (docs/08, « Le processus d'entrée »): from a card, a phone, a folder, copied
on this computer. What is there is only read, never changed nor erased; what is already known
stays there; each copy is checked, and never goes over a file.

``supports`` finds the cards, phones and sticks; ``Known`` is what the library has; ``Arrival`` looks at
one place (``look``) then, through a border (core/border: the only way in), copies (``copies``: one work for each photo, with what goes with it).
All but ``Known`` may run in a worker thread. No Qt.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import ClassVar

from .elements import Kind, kind_for
from .border import A_FOLDER, FILE, HER_DEVICE, SETTINGS, Border
from .packaging import PARTIAL
from .replicas import Fingerprinter
from .scan import iter_files
from .volumes import Mount, removable

PICTURES = "DCIM"  # Where every camera and phone puts its photos.
BLOCK = 1 << 20
SAME = 2.0  # A memory card tells the time to two seconds,
NUMBERED = re.compile(r" \(\d+\)(?=\.|$)")  # « IMG_0001 (2).JPG », as ``_Names`` calls it.
HOUR, ZONES = 3600, 14  # and in local time: a whole number of hours apart, on another system.


@dataclass(frozen=True)
class Support:
    """A card, a phone: its name, where its photos are."""

    name: str
    identity: str
    folders: tuple[Path, ...]
    border: ClassVar[Border] = HER_DEVICE

    def offered(self, before_her: bool) -> bool:
        """Its new photos are offered by themselves; ``before_her``: plugged in while she is here."""
        return True


class Stick(Support):
    """A USB stick: it may hold anything, and she may have plugged it in for something else.
    Offered only if she was in the application then; else « Importer des photos… » names it."""

    border = A_FOLDER

    def offered(self, before_her: bool) -> bool:
        return before_her


def supports(mounts: Iterable[Mount], stick: Callable[[Path], bool] = removable) -> list[Support]:
    """Those here now, cards and phones by their folder « DCIM », at the top or in one of a
    phone's storages; else a stick, all of it."""
    found = {}
    for mount in mounts:
        if str(mount.path) == os.sep or mount.identity.startswith("net:"):
            continue
        try:
            inside = [Path(e.path) for e in os.scandir(mount.path) if e.is_dir()]
        except OSError:
            continue
        folders = [p for p in inside if p.name.upper() == PICTURES]
        if not folders and mount.identity.startswith(("gvfs:", "usb:")):
            folders = [p / PICTURES for p in inside if (p / PICTURES).is_dir()]
        if folders:
            found.setdefault(mount.identity, Support(mount.name or mount.path.name, mount.identity, tuple(folders)))
        elif stick(mount.path):
            found.setdefault(mount.identity, Stick(mount.name or mount.path.name, mount.identity, (mount.path,)))
    return list(found.values())


@dataclass(frozen=True)
class _File:
    name: str
    mtime: float
    path: Path | None  # None: thrown away for good, only remembered.
    fingerprint: str | None = None


class Known:
    """The photos the library has, those in its trash, those thrown away for good: not brought
    again. Made on the main thread, then only read."""

    def __init__(self, library) -> None:
        self._by_size: dict[int, list[_File]] = {}
        said = library.replicas.fingerprints
        for e in library.elements():
            self._add(e.size, _File(e.path.name.lower(), e.mtime, e.path, said.get(e.path)))
        for entry, e in library.trashed():
            self._add(e.size, _File(entry.original.name.lower(), e.mtime, e.path))
        for size, name, mtime in _thrown(library.engine):
            self._add(size, _File(name.lower(), mtime, None))

    def _add(self, size: int, file: _File) -> None:
        self._by_size.setdefault(size, []).append(file)

    def has(self, name: str, size: int, mtime: float) -> bool:
        """Surely: the same name, size and time."""
        return any(_bare(f.name) == _bare(name.lower()) and _same_time(f.mtime, mtime) for f in self._by_size.get(size, ()))

    def like(self, size: int) -> tuple[_File, ...]:
        """Those it may be, renamed or its time lost: their content will tell."""
        return tuple(f for f in self._by_size.get(size, ()) if f.path is not None)


def _bare(name: str) -> str:
    return NUMBERED.sub("", name)


def _same_time(a: float, b: float) -> bool:
    hours = round((a - b) / HOUR)
    return abs(hours) <= ZONES and abs(a - b - hours * HOUR) <= SAME


def _thrown(engine) -> list[tuple[int, str, float]]:
    """What « Vider la corbeille » destroyed (size, name, time), as the journal remembers it."""
    names, found = {}, []
    for kind, before in engine.db.execute(
            "SELECT e.kind, e.before FROM event e JOIN operation o ON o.id = e.op "
            "WHERE o.name = 'Vider la corbeille' AND e.kind IN ('unlink', 'delete') ORDER BY e.seq"):
        said = json.loads(before)
        attributes = said.get("attributes") or {}
        if kind == "unlink" and said["nature"] == "in_trash":
            names[attributes["stored"]] = Path(attributes["path"]).name
        elif said.get("type") == "File" and "size" in attributes and "mtime" in attributes:
            name = names.get(Path(attributes.get("path", "")).name)
            if name is not None:
                found.append((attributes["size"], name, attributes["mtime"]))
    return found


@dataclass(frozen=True)
class Item:
    """One photo there, and the files that go with it (a ``Parcel``)."""

    needs: ClassVar[frozenset[str]] = frozenset({FILE})
    path: Path
    size: int
    mtime: float
    companions: tuple[Path, ...] = ()
    like: tuple[_File, ...] = ()

    @property
    def gives(self) -> frozenset[str]:
        return frozenset({FILE, SETTINGS}) if self.companions else frozenset({FILE})

    def without(self, natures: frozenset[str]) -> Item:
        return replace(self, companions=()) if SETTINGS in natures else self

    @property
    def day(self):
        return datetime.fromtimestamp(self.mtime).date()


@dataclass
class Found:
    """What a look says."""

    new: list[Item] = field(default_factory=list)  # The oldest first.
    here: int = 0  # Already known.
    others: int = 0  # Neither photos nor videos: left there.

    def since(self, day) -> list[Item]:
        return [i for i in self.new if i.day >= day]


def _accompanied(items: list[Item], beside: list[Path]) -> list[Item]:
    """Each with the files that go with it (as core/scan.companions_of, without listing its
    folder for each: a phone takes long to answer)."""
    by_base: dict[tuple[Path, str], list[Path]] = {}
    for path in beside:
        by_base.setdefault((path.parent, path.name.lower().rpartition(".")[0]), []).append(path)
    if not by_base:
        return items
    found = []
    for item in items:
        name = item.path.name.lower()
        with_it = [p for base in dict.fromkeys((name, f"{name}.out", name.rpartition(".")[0]))
                   for p in by_base.get((item.path.parent, base), ())]
        found.append(replace(item, companions=tuple(with_it)) if with_it else item)
    return found


class Stopped(Exception):
    """« Arrêter »: what is not copied yet is not."""


class Spoilt(OSError):
    """A copy that is not what was read."""


class Arrival:
    def __init__(self, folders: Sequence[Path], known: Known) -> None:
        self.folders, self.known = tuple(folders), known
        self.stopped = False
        self.seen = 0  # Files looked at so far: a camera answers slowly.

    def look(self) -> Found:
        found = Found()
        for folder in self.folders:
            os.scandir(folder).close()  # Taken away: said, not « nothing there ».
            beside: list[Path] = []
            items = []
            for path, stat in iter_files(folder, beside):
                if self.stopped:
                    raise Stopped
                self.seen += 1
                if kind_for(path) is Kind.OTHER:
                    found.others += 1
                elif self.known.has(path.name, stat.st_size, stat.st_mtime):
                    found.here += 1
                else:
                    items.append(Item(path, stat.st_size, stat.st_mtime, like=self.known.like(stat.st_size)))
            found.new += _accompanied(items, beside)
        found.new.sort(key=lambda i: (i.mtime, i.path))
        return found

    def copies(self, items: Sequence[Item], into: Path, border: Border) -> dict[Item, Callable[[], Path | None]]:
        """Each to do, in any thread but one at a time: where the copy is, None: it was here, renamed."""
        names = _Names(into)
        return {item: lambda item=item: self._copy(border.pass_in(item), into, names) for item in items}

    def _copy(self, item: Item, into: Path, names: _Names) -> Path | None:
        if self.stopped:
            raise Stopped
        into.mkdir(parents=True, exist_ok=True)
        base = names.of(item.path)
        target = into / base(item.path.name)
        partial = target.with_name(target.name + PARTIAL)
        try:
            said = self._written(item.path, partial)
            if any(said == _content(f) for f in item.like):
                return None
            _named(partial, target)
        finally:
            partial.unlink(missing_ok=True)
        for companion in item.companions:
            beside = into / base(companion.name)
            if not beside.exists():  # An IMG_1.xmp serves the RAW and the JPEG: with the first.
                partial = beside.with_name(beside.name + PARTIAL)
                try:
                    self._written(companion, partial)
                    _named(partial, beside)
                finally:
                    partial.unlink(missing_ok=True)
        return target

    def _written(self, source: Path, partial: Path) -> str:
        """Copied, its time kept, read again from the disk and compared; its fingerprint."""
        read = hashlib.blake2b(digest_size=32)
        before = source.stat()
        with open(source, "rb") as file, open(partial, "xb") as copy:
            while block := file.read(BLOCK):
                if self.stopped:
                    raise Stopped
                read.update(block)
                copy.write(block)
            copy.flush()
            os.fsync(copy.fileno())
        os.utime(partial, ns=(before.st_atime_ns, before.st_mtime_ns))
        said = f"blake2b:{read.hexdigest()}"
        again = Fingerprinter()(partial)
        if again is None or again[:2] != (said, before.st_size):
            raise Spoilt(f"{source.name} : la copie n'est pas identique")
        return said


def _named(partial: Path, target: Path) -> None:
    """Its own name, never over a file (as core/versions)."""
    try:
        os.link(partial, target)
    except FileExistsError:
        raise
    except OSError:  # A disk without hard links (a USB key).
        if target.exists():
            raise FileExistsError(target) from None
        os.rename(partial, target)


def _content(file: _File) -> str | None:
    if file.fingerprint is not None:
        return file.fingerprint
    found = Fingerprinter()(file.path)
    return found[0] if found is not None else None


class _Names:
    """Names free in a folder. A card has several IMG_0001 (100CANON, 101CANON): the second is
    « IMG_0001 (2) », with all that bears its name (its RAW, its settings)."""

    def __init__(self, into: Path) -> None:
        self._given: dict[tuple[Path, str], int] = {}
        try:
            self._taken = {_stem(e.name) for e in os.scandir(into)}
        except OSError:
            self._taken = set()

    def of(self, path: Path) -> Callable[[str], str]:
        key = (path.parent, _stem(path.name))
        if key not in self._given:
            n = 1
            while self._with(key[1], n) in self._taken:
                n += 1
            self._given[key] = n
            self._taken.add(self._with(key[1], n))
        n = self._given[key]
        return lambda name: self._with(name[:len(key[1])], n) + name[len(key[1]):]

    @staticmethod
    def _with(stem: str, n: int) -> str:
        return stem if n == 1 else f"{stem} ({n})"


def _stem(name: str) -> str:
    return name.lower().split(".", 1)[0]


def room(folder: Path, items: Iterable[Item]) -> int:
    """Bytes left on the disk of ``folder`` (perhaps not made yet) once they are there; < 0: too few."""
    there = folder
    while not there.exists():
        there = there.parent
    return shutil.disk_usage(there).free - sum(i.size for i in items)


__all__ = ["Arrival", "Found", "Item", "Known", "Spoilt", "Stopped", "Support", "room", "supports"]
