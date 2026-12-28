"""Access points: how this device reaches the files of an opened folder
(docs/05, « Points d'accès », decided 2026-12-28).

An access point says which volumes it reaches and where (its places),
whether they are here now, how to list their files, how to call the disk
the person must plug in, and what can be done there. ``Access`` is the
base: what every access point answers, and what is the same for all (a
medium away: its photos stay known, from the universe). ``FolderAccess``
is the file system of this device: a folder, and the disks mounted in it
(a USB disk, a memory card, a share mounted by the system). Later:
``WebDavAccess`` and ``NextcloudAccess``, ``PhoneAccess``: each one more
class, the library unchanged.

Read only: nothing is written on a disk to reach it.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from .scan import iter_files
from .volumes import Mount, Place, settle, under


class Access:
    """An opened folder, as this device reaches it. ``places``: its own place
    last, the disks mounted inside it first (core/volumes.settle)."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.places: tuple[Place, ...] = ()
        self.away = False  # The folder cannot be reached now: its disk unplugged, its share gone.

    # -- where its files are --------------------------------------------------------

    @property
    def own(self) -> Place:
        """The folder's own place, on its own disk."""
        return self.places[-1]

    @property
    def volume(self) -> str:
        return self.own.volume

    def place_of(self, path: Path) -> Place:
        if len(self.places) == 1:
            return self.places[0]
        return next(p for p in self.places if p.contains(path))

    def settle(self, engine, now: list[Mount]) -> None:
        """Where the folder is now: its disk, and the disks inside it."""
        raise NotImplementedError

    # -- here or not ----------------------------------------------------------------

    @property
    def away_inside(self) -> tuple[str, ...]:
        """The places inside the folder whose disk is not here now."""
        return tuple(str(p.path) for p in self.places[:-1] if p.away)

    def is_away(self, path: Path) -> bool:
        """The file cannot be read now: the folder, or the disk it is on, is away."""
        if self.away:
            return True
        text = str(path)
        return any(text.startswith(away + os.sep) for away in self.away_inside)

    def reachable(self, holds_files: bool) -> bool:
        """Whether the folder can be read now; ``holds_files``: it is known to
        hold files (then an empty folder is a mount point without its disk)."""
        raise NotImplementedError

    def gone(self) -> bool:
        """A cheap look: it was here, it is not any more."""
        raise NotImplementedError

    def changed_inside(self, now: list[Mount]) -> bool:
        """A disk was mounted or unmounted inside it since it was settled."""
        return False

    def disk_name(self, path: Path) -> str:
        """What to call the medium a file is on, to ask for it (« Branchez … »):
        its disk, when the disk is not here (a phone: its model); else the
        folder that is missing (the opened one, or a disk mounted inside it)."""
        place = self.place_of(path)
        if place.away and place.disk:
            return place.disk
        if place is self.own:
            return self.root.name or str(self.root)
        return place.path.name or str(place.path)

    # -- its files ------------------------------------------------------------------

    def files(self, sidecars: list | None = None) -> Iterator[tuple[Path, os.stat_result]]:
        """Its files, with their size and date (core/scan.iter_files); may run
        in a worker thread: it reads only the medium, nothing of the universe."""
        raise NotImplementedError


class FolderAccess(Access):
    """A folder of this device's file system, and the disks mounted in it."""

    def settle(self, engine, now):
        self.places = settle(engine, self.root, now)
        if self.own.away:
            self.away = True

    def reachable(self, holds_files):
        try:
            with os.scandir(self.root) as entries:
                if next(entries, None) is not None:
                    return True
        except OSError:
            return False
        return not holds_files

    def gone(self):
        return not os.path.isdir(self.root)

    def changed_inside(self, now):
        inside = {m.path for m in under(self.root, now)}
        return inside != {p.path for p in self.places[:-1] if not p.away}

    def files(self, sidecars=None):
        return iter_files(self.root, sidecars)


__all__ = ["Access", "FolderAccess"]
