"""Internal, restorable trash.

One hidden folder at the root of each opened folder (so a move never copies
across disks) and a JSON manifest that remembers where each file came from.
Files are moved, never rewritten: bytes and modification time are kept.
Only ``empty()`` destroys anything.
"""

from __future__ import annotations

import errno
import json
import os
import shutil
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath

from .scan import TRASH_DIR_NAME

MANIFEST_NAME = "manifest.json"
MANIFEST_VERSION = 1


class TrashError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class TrashEntry:
    id: str
    original: Path
    stored: Path
    trashed_at: datetime
    # The sidecars that went with it (core/scan.companions_of): (original, stored).
    companions: tuple[tuple[Path, Path], ...] = ()


def _move(source: Path, target: Path) -> None:
    """Move a file, keeping its bytes and modification time."""
    try:
        os.rename(source, target)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        # A mount point inside the opened folder: copy then remove.
        shutil.copy2(source, target)
        os.remove(source)


def _hide_on_windows(path: Path) -> None:
    if sys.platform == "win32":
        import ctypes

        FILE_ATTRIBUTE_HIDDEN = 0x02
        ctypes.windll.kernel32.SetFileAttributesW(str(path), FILE_ATTRIBUTE_HIDDEN)


class Trash:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.folder = self.root / TRASH_DIR_NAME
        self._manifest = self.folder / MANIFEST_NAME

    # -- manifest -----------------------------------------------------------

    def _read(self) -> dict[str, dict[str, str]]:
        try:
            data = json.loads(self._manifest.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as error:
            raise TrashError(f"Manifeste de corbeille illisible : {error}") from error
        return dict(data.get("entries", {}))

    def _write(self, entries: dict[str, dict[str, str]]) -> None:
        payload = {"version": MANIFEST_VERSION, "entries": entries}
        temporary = self._manifest.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        os.replace(temporary, self._manifest)

    def _entry(self, entry_id: str, record: dict[str, str]) -> TrashEntry:
        return TrashEntry(
            id=entry_id,
            original=self.root.joinpath(*PurePosixPath(record["original"]).parts),
            stored=self.folder / record["stored"],
            trashed_at=datetime.fromisoformat(record["trashed_at"]),
            companions=tuple((self.root.joinpath(*PurePosixPath(c["original"]).parts), self.folder / c["stored"])
                             for c in record.get("companions", ())),
        )

    # -- public API ---------------------------------------------------------

    def entries(self) -> list[TrashEntry]:
        return [self._entry(key, record) for key, record in self._read().items()]

    def __len__(self) -> int:
        return len(self._read())

    def put(self, path: Path, entry_id: str | None = None,
            trashed_at: datetime | None = None) -> TrashEntry:
        """Move a file of this root into the trash. ``entry_id`` and
        ``trashed_at``: those of an earlier stay, when the move is redone,
        so that what the universe recorded stays true."""
        path = Path(path)
        absolute = Path(os.path.abspath(path))
        if not absolute.is_relative_to(self.root):
            raise TrashError(f"{path} n'est pas dans {self.root}")
        if absolute.is_relative_to(self.folder):
            raise TrashError(f"{path} est déjà dans la corbeille")
        if not absolute.is_file():
            raise TrashError(f"{path} n'est pas un fichier")

        entries = self._read()
        try:
            self.folder.mkdir(exist_ok=True)
        except OSError as error:
            raise TrashError(f"Impossible de créer la corbeille : {error}") from error
        _hide_on_windows(self.folder)

        entry_id = entry_id or uuid.uuid4().hex
        if entry_id in entries:
            raise TrashError(f"Élément de corbeille déjà présent : {entry_id}")
        stored_name = entry_id + absolute.suffix
        record = {
            "original": absolute.relative_to(self.root).as_posix(),
            "stored": stored_name,
            "trashed_at": (trashed_at or datetime.now()).isoformat(timespec="seconds"),
        }
        stored = self.folder / stored_name
        # Its sidecars go with it (an XMP, an ART or RawTherapee file…), back with it.
        from .scan import companions_of
        def kept(i: int, companion: Path) -> Path:  # « <entry>.1.xmp », « <entry>.2.out.arp »
            name = companion.name
            tail = name[len(absolute.name):] if name.lower().startswith(absolute.name.lower()) else companion.suffix
            return self.folder / f"{entry_id}.{i}{tail}"
        moves = [(absolute, stored)] + [(c, kept(i, c)) for i, c in enumerate(companions_of(absolute), 1)]
        done = []
        try:
            for source, target in moves:
                _move(source, target)
                done.append((source, target))
        except OSError as error:
            for source, target in reversed(done):
                _move(target, source)
            raise TrashError(f"Impossible de déplacer {path} : {error}") from error
        if len(moves) > 1:
            record["companions"] = [{"original": s.relative_to(self.root).as_posix(), "stored": t.name}
                                    for s, t in moves[1:]]
        entries[entry_id] = record
        try:
            self._write(entries)
        except OSError as error:
            for source, target in reversed(done):  # Never leave a file the manifest does not know.
                _move(target, source)
            raise TrashError(f"Impossible d'écrire le manifeste : {error}") from error
        return self._entry(entry_id, record)

    def restore(self, entry_id: str) -> Path:
        """Put a file back where it was; refuses to overwrite anything."""
        entries = self._read()
        if entry_id not in entries:
            raise TrashError(f"Élément de corbeille inconnu : {entry_id}")
        entry = self._entry(entry_id, entries[entry_id])
        moves = [(entry.stored, entry.original)] + [(s, o) for o, s in entry.companions if s.exists()]
        for _, original in moves:
            if original.exists():
                raise TrashError(f"{original} existe déjà")
        done = []
        try:
            entry.original.parent.mkdir(parents=True, exist_ok=True)
            for stored, original in moves:
                _move(stored, original)
                done.append((stored, original))
        except OSError as error:
            for stored, original in reversed(done):
                _move(original, stored)
            raise TrashError(f"Impossible de restaurer {entry.original} : {error}") from error
        del entries[entry_id]
        self._write(entries)
        return entry.original

    def find(self, original: Path) -> TrashEntry | None:
        """The latest entry that came from ``original``, if any."""
        found = [e for e in self.entries() if e.original == Path(original)]
        return max(found, key=lambda e: e.trashed_at) if found else None

    def destroy(self, entry_id: str) -> None:
        """Destroy one stored file: only « Vider la corbeille » calls this."""
        entries = self._read()
        if entry_id not in entries:
            raise TrashError(f"Élément de corbeille inconnu : {entry_id}")
        entry = self._entry(entry_id, entries[entry_id])
        try:
            entry.stored.unlink(missing_ok=True)
            for _, stored in entry.companions:
                stored.unlink(missing_ok=True)
        except OSError as error:
            raise TrashError(f"Impossible de détruire {entry.original.name} : {error}") from error
        del entries[entry_id]
        if entries:
            self._write(entries)
        else:
            self._manifest.unlink(missing_ok=True)
            try:
                self.folder.rmdir()
            except OSError:
                pass  # Something unknown is in there: leave it alone.

    def empty(self) -> int:
        """« Vider la corbeille »: the only destructive operation. Returns the count."""
        entries = self.entries()
        for entry in entries:
            entry.stored.unlink(missing_ok=True)
            for _, stored in entry.companions:
                stored.unlink(missing_ok=True)
        if self.folder.exists():
            self._manifest.unlink(missing_ok=True)
            try:
                self.folder.rmdir()
            except OSError:
                pass  # Something unknown is in there: leave it alone.
        return len(entries)
