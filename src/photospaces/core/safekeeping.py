"""Her work kept on a second disk: each backup of the universe (engine/backup) is copied
there too, when the disk is here. A disk that breaks down takes the photos' tags, albums and
retouches with it otherwise.

The disk is known as every volume is (core/volumes): plugged elsewhere, it is found again. In
the folder she chose, « PhotoSpaces/<this universe> »: two persons may share one disk, and
nothing else there is ever touched. No Qt.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from photospaces.engine import BackupError, Engine, backups, send, taken_at

from .volumes import Mount, deepest, same_disk, system_mounts

KEY = "backup/elsewhere"  # In the universe: a new computer finds the same disk.
LAST = "backup/elsewhere/last"  # The name of the last backup copied there: said while it is away.
FOLDER = "PhotoSpaces"
KEPT = 10
README = "A-LIRE.txt"
SAID = """Ces fichiers sont des copies de votre travail dans la photothèque PhotoSpaces :
noms, lieux, albums, retouches. Vos photos n'y sont pas.

Pour les reprendre sur un autre ordinateur : installez PhotoSpaces, puis
« Réglages », « Noms, albums, retouches », « Reprendre une copie… ».
"""


@dataclass(frozen=True)
class Chosen:
    """A folder on a disk, wherever the disk is plugged."""

    identity: str  # The disk's (core/volumes.Mount).
    inside: str  # The folder, from the disk's root.
    name: str  # What to call it, to ask for it.


class SecondDisk:
    def __init__(self, engine: Engine, mounts: Callable[[], list[Mount]] = system_mounts) -> None:
        self.engine, self.mounts = engine, mounts

    @property
    def chosen(self) -> Chosen | None:
        said = self.engine.meta(KEY)
        return Chosen(**json.loads(said)) if said else None

    def choose(self, folder: Path | None) -> None:
        """None: no longer copied anywhere; what is there stays there."""
        said, folder = "", folder.resolve() if folder is not None else None
        mount = deepest(folder, self.mounts()) if folder is not None else None
        if folder is not None and mount is not None:
            inside = folder.relative_to(mount.path).as_posix()
            said = json.dumps({"identity": mount.identity, "inside": inside, "name": mount.name or folder.name})
        self.engine.set_meta(KEY, said)
        self.engine.set_meta(LAST, "")

    def is_same_disk(self, folder: Path) -> bool:
        """It would be lost with the universe."""
        return same_disk(folder, self.engine.universe_path, self.mounts())

    def folder(self) -> Path | None:
        """Where the copies go; None: the disk, or the folder chosen, is not here."""
        chosen = self.chosen
        if chosen is None:
            return None
        for mount in self.mounts():
            there = mount.path / chosen.inside
            if mount.identity == chosen.identity and there.is_dir():
                return there / FOLDER / self.engine.universe[:8]
        return None

    def to_copy(self, here: Path) -> tuple[Path, Path] | None:
        """The last backup of ``here`` and where it goes, if it is not there yet."""
        kept, folder = backups(here), self.folder()
        if not kept or folder is None or (folder / kept[-1].name).exists():
            return None
        return kept[-1], folder

    def copied(self, backup: Path) -> None:
        self.engine.set_meta(LAST, backup.name)

    def at_close(self, here: Path) -> None:
        """The window is closed: a disk plugged in only; a share that does not answer would hold
        the application. What cannot be copied will be at the next launch."""
        chosen = self.chosen
        todo = self.to_copy(here) if chosen is not None and chosen.identity.startswith(("uuid:", "serial:")) else None
        if todo is not None:
            try:
                self.copied(copy(*todo))
            except (BackupError, OSError):
                pass

    @property
    def last(self) -> datetime | None:
        """When the last backup copied there was made."""
        name = self.engine.meta(LAST)
        return taken_at(Path(name)) if name else None


def copy(backup: Path, folder: Path) -> Path:
    """In a worker thread: a disk may be slow."""
    there = send(backup, folder, KEPT)
    readme = folder.parent / README
    if not readme.exists():
        readme.write_text(SAID, "utf-8")
    return there


def found(folder: Path) -> list[Path]:
    """The backups in a folder she shows, or in those « copy » makes under it; the last first."""
    there = [folder, *(d for up in (folder, folder / FOLDER) if up.is_dir() for d in up.iterdir() if d.is_dir())]
    kept = {p for d in dict.fromkeys(there) for p in backups(d)}
    return sorted(kept, key=lambda p: p.name, reverse=True)


__all__ = ["Chosen", "SecondDisk", "copy", "found"]
