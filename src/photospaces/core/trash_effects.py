"""The trash as external effects of the engine's operations (docs/05,
« Effets externes », migration step 5).

The engine knows nothing of files: these handlers tell it how to move a file
into its volume's trash and back, how to destroy it, and how to see on the
disk whether that happened. A volume is reached through the folder opened
on this device; an effect on a volume that is not there is refused, and an
interrupted one waits for its disk.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path, PurePosixPath

from photospaces.engine import EffectError, mount_of

from .trash import Trash, TrashError

TRASH_MOVE = "trash_move"
TRASH_DESTROY = "trash_destroy"


class _OnVolume:
    def __init__(self, library) -> None:
        self.library = library

    def _root(self, data: dict) -> Path:
        mount = mount_of(self.library.engine, data["volume"])
        if mount is None or mount not in self.library.roots or mount in self.library.unplugged:
            raise EffectError("le dossier de cette photo n'est pas ouvert, ou son disque n'est pas branché")
        return mount

    def _trash(self, data: dict) -> tuple[Path, Trash]:
        root = self._root(data)
        return root, self.library.trash_of(root)

    @staticmethod
    def _path(root: Path, relative: str) -> Path:
        return root.joinpath(*PurePosixPath(relative).parts)

    def ready(self, data: dict) -> bool:
        try:
            self._root(data)
        except EffectError:
            return False
        return True


class TrashMove(_OnVolume):
    """``apply``: into the trash; ``compensate``: back where it was.

    Redone (redo, or putting back an interrupted restore), the move reuses
    the entry and the date of the first time: an effect done again gives the
    same result, so the events the journal replays stay true."""

    reversible = True

    @staticmethod
    def _result(data: dict, entry) -> dict:
        return {"volume": data["volume"], "path": data["path"], "entry": entry.id,
                "stored": entry.stored.name, "trashed_at": entry.trashed_at.isoformat()}

    def apply(self, data: dict) -> dict:
        root, trash = self._trash(data)
        earlier = datetime.fromisoformat(data["trashed_at"]) if "trashed_at" in data else None
        try:
            entry = trash.put(self._path(root, data["path"]), data.get("entry"), earlier)
        except TrashError as error:
            raise EffectError(str(error)) from error
        return self._result(data, entry)

    def compensate(self, data: dict) -> dict:
        _, trash = self._trash(data)
        try:
            trash.restore(data["entry"])
        except TrashError as error:
            raise EffectError(str(error)) from error
        return dict(data)  # What a redo needs to give the same result.

    def check(self, action: str, data: dict) -> dict | None:
        root, trash = self._trash(data)
        original = self._path(root, data["path"])
        entry = trash.find(original)
        in_trash = entry is not None and entry.stored.exists()
        if in_trash and original.exists():
            raise EffectError(f"{original.name} est à la fois à sa place et dans la corbeille")
        if not in_trash and not original.exists():
            raise EffectError(f"{original.name} n'est ni à sa place ni dans la corbeille")
        if action == "apply":
            return self._result(data, entry) if in_trash else None
        return dict(data) if not in_trash else None


class TrashDestroy(_OnVolume):
    """« Vider la corbeille »: the file is destroyed, nothing undoes it."""

    reversible = False

    def apply(self, data: dict) -> dict:
        _, trash = self._trash(data)
        try:
            trash.destroy(data["entry"])
        except TrashError as error:
            raise EffectError(str(error)) from error
        return {"volume": data["volume"], "entry": data["entry"], "destroyed_at":
                datetime.now().isoformat(timespec="seconds")}

    def compensate(self, data: dict) -> dict:
        raise EffectError("un fichier détruit ne revient pas")

    def check(self, action: str, data: dict) -> dict | None:
        _, trash = self._trash(data)
        if any(e.id == data["entry"] for e in trash.entries()):
            return None
        return {"volume": data["volume"], "entry": data["entry"]}
