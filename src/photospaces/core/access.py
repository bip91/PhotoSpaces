"""Access points: how this device reaches the files of an opened folder
(docs/05, « Points d'accès », decided 2026-12-28).

An access point says which volumes it reaches and where (its places),
whether they are here now, how to list their files, how to call the disk
the person must plug in, and what can be done there. ``Access`` is the
base: what every access point answers, and what is the same for all (a
medium away: its photos stay known, from the universe). ``FolderAccess``
is the file system of this device: a folder, and the disks mounted in it
(a USB disk, a memory card, a share mounted by the system). ``NextcloudAccess``
(core/cloudfiles) reads by the network: its files are brought when they are
needed. Later ``PhoneAccess``: one more class, the library unchanged.

Read only: nothing is written on a disk to reach it.
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from pathlib import Path

from .exif import Header
from .marks import Marks
from .picasa import read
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

    note = "débranché"  # A word for its line while it is away.

    def why_away(self, path: Path) -> str:
        return f"le disque de « {self.disk_name(path)} » n'est pas branché"

    lost = False  # Its last look could not be finished: what it did not list is not gone.
    said_wrong = ""  # Why its last look failed, if it knows, in the person's words.

    def again(self) -> None:
        """Something changed that may bring it back (an account linked again): look now."""

    @property
    def address(self) -> str:
        """Where it is, for the person."""
        return str(self.root)

    # -- its files ------------------------------------------------------------------

    read_only = False  # Nothing of ours is written there, nor moved to a trash.

    def header(self, path: Path) -> Header | None:
        """What the medium itself says of a photo, without its file; None: to be read in it."""
        return None

    def is_here(self, path: Path) -> bool:
        """The file can be read as it is; else it is to be brought first (``bring``)."""
        return True

    def bring(self, path: Path) -> None:
        """Make the file readable at its path; raises, in the person's words. In a worker thread."""

    def picture(self, path: Path, side: int) -> bytes | None:
        """A small picture of a file not here, made by the medium. In a worker thread."""
        return None

    # -- what is said of them there ---------------------------------------------------

    tells = False  # The person may have said things of her photos there (``marks``).
    says_by = ""  # What proposes the places it says (core/proposals).

    @property
    def teller(self) -> str:
        """Who says them."""
        return self.disk_name(self.root)

    take_up = "Reprendre vos favoris, albums, étiquettes…"

    def marks(self) -> Marks:
        """Her favourites, tags, comments, albums there. In a worker thread; raises in her words."""
        return Marks()

    def places_told(self) -> Mapping[Path, str]:
        """Where it says photos were taken: a name, worked out there from their coordinates."""
        return {}

    def web_address(self, path: Path) -> str:
        """Its page on the Web, if the medium has one."""
        return ""

    def files(self, sidecars: list | None = None) -> Iterator[tuple[Path, os.stat_result]]:
        """Its files, with their size and date (core/scan.iter_files); may run
        in a worker thread: it reads only the medium, nothing of the universe."""
        raise NotImplementedError


class FolderAccess(Access):
    """A folder of this device's file system, and the disks mounted in it. Picasa may have left
    what she did in it (core/picasa)."""

    teller = "Picasa"
    take_up = "Reprendre votre travail de Picasa…"

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self._notes: tuple[Path, ...] = ()  # Picasa's, as last listed.

    @property
    def tells(self) -> bool:
        return bool(self._notes)

    def marks(self) -> Marks:
        return read(self._notes)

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
        notes: list[Path] = []
        yield from iter_files(self.root, sidecars, notes)
        self._notes = tuple(notes)


__all__ = ["Access", "FolderAccess"]
