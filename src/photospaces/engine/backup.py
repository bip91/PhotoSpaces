"""Backups of the universe: the engine is the truth (docs/05, A10), so its
database is copied regularly, over several generations, and every copy is
checked before it counts.

A backup is a complete SQLite database, made by SQLite's online backup from
the open connection: consistent even while the application runs. Nothing is
ever destroyed by a restore: the database it replaces is kept aside.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

PREFIX = "universe-"
SUFFIX = ".sqlite"
STAMP = "%Y%m%d-%H%M%S"
STAGED = "universe-to-restore.sqlite"  # Beside the universe: takes its place at the next launch.


class BackupError(RuntimeError):
    pass


@dataclass(frozen=True)
class BackupPolicy:
    """Where and how often. The folder should be on another disk; by default
    it is in the data folder, until the person who installs chooses one."""

    folder: Path
    keep: int = 10
    every: timedelta = timedelta(hours=24)


def backups(folder: Path) -> list[Path]:
    """Existing backups, oldest first."""
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.name.startswith(PREFIX) and p.name.endswith(SUFFIX))


def taken_at(path: Path) -> datetime:
    stamp = path.name[len(PREFIX):-len(SUFFIX)].split("_")[0]
    return datetime.strptime(stamp, STAMP)


def _last_operation(path: Path) -> int:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return db.execute("SELECT coalesce(max(id), 0) FROM operation").fetchone()[0]
    finally:
        db.close()


def _check(path: Path) -> None:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        result = db.execute("PRAGMA integrity_check").fetchone()[0]
        version = db.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    finally:
        db.close()
    if result != "ok" or version is None:
        raise BackupError(f"backup {path.name} is not sound: {result}")


def backup_now(engine, folder: Path, now: datetime | None = None) -> Path:
    """Copy the universe into ``folder``, check the copy, return it."""
    return _write(engine.db, folder, now)


def backup_aside(universe: Path, policy: BackupPolicy) -> Path:
    """The same in a worker thread, by a connection of its own: the application goes on."""
    db = sqlite3.connect(f"{Path(universe).absolute().as_uri()}?mode=ro", uri=True)
    try:
        path = _write(db, policy.folder, None)
    finally:
        db.close()
    prune(policy.folder, policy.keep)
    return path


def _write(db: sqlite3.Connection, folder: Path, now: datetime | None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    base = f"{PREFIX}{(now or datetime.now()).strftime(STAMP)}"
    target, i = folder / f"{base}{SUFFIX}", 1
    while target.exists():  # Two backups in the same second.
        target, i = folder / f"{base}_{i}{SUFFIX}", i + 1
    partial = target.with_name(target.name + ".part")
    copy = sqlite3.connect(partial)
    try:
        db.backup(copy, name="main")
        # The copy inherits WAL mode: back to a single self-contained file,
        # or checking it would leave -wal and -shm files behind.
        copy.execute("PRAGMA journal_mode=DELETE")
    finally:
        copy.close()
    try:
        _check(partial)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    partial.rename(target)
    return target


def prune(folder: Path, keep: int) -> list[Path]:
    """Remove the oldest backups beyond ``keep``. Only files this module made."""
    old = backups(folder)[:-keep] if keep > 0 else []
    for path in old:
        path.unlink()
    return old


def is_due(engine, policy: BackupPolicy, now: datetime | None = None) -> bool:
    existing = backups(policy.folder)
    if not existing:
        return True
    latest = existing[-1]
    return (now or datetime.now()) - taken_at(latest) >= policy.every and \
        _last_operation(latest) != engine.last_operation()


def maybe_backup(engine, policy: BackupPolicy, now: datetime | None = None) -> Path | None:
    """Back up when there is none yet, or when the latest is older than
    ``policy.every`` and the universe changed since. Called at opening and
    at closing."""
    now = now or datetime.now()
    if not is_due(engine, policy, now):
        return None
    path = backup_now(engine, policy.folder, now)
    prune(policy.folder, policy.keep)
    return path


def _digest(path: Path) -> bytes:
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "blake2b").digest()


def _copied(source: Path, target: Path) -> None:
    """Whole, and the same, or not there at all."""
    partial = target.with_name(target.name + ".part")
    try:
        with open(source, "rb") as read, open(partial, "wb") as written:
            shutil.copyfileobj(read, written, 1 << 20)
            written.flush()
            os.fsync(written.fileno())
        if _digest(partial) != _digest(source):
            raise BackupError(f"{target.name} was not copied as it is")
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def send(backup: Path, folder: Path, keep: int) -> Path:
    """A backup copied into another folder too, ``keep`` generations there. No database is
    opened there (a share locks files its own way); may run in a worker thread."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / backup.name
    if not target.exists():
        _copied(backup, target)
    prune(folder, keep)
    return target


def stage(backup: Path, universe: Path) -> None:
    """This backup takes the place of the universe at the next launch (``take_staged``): the
    universe is open now."""
    _check(backup)
    _copied(backup, universe.with_name(STAGED))


def take_staged(universe: Path, cache: Path) -> Path | None:
    """Before the universe is opened: the backup staged takes its place, and the projections
    (``cache``) are made again. Where what it replaced is kept; None: nothing was staged."""
    staged = universe.with_name(STAGED)
    if not staged.exists():
        return None
    aside = restore(staged, universe)
    staged.unlink()
    for suffix in ("", "-wal", "-shm"):
        cache.with_name(cache.name + suffix).unlink(missing_ok=True)
    return aside


def restore(backup: Path, universe: Path, now: datetime | None = None) -> Path:
    """Put a backup in place of the universe; the engine must be closed.
    The replaced database is kept next to it; returns where."""
    _check(backup)
    stamp = (now or datetime.now()).strftime(STAMP)
    aside = universe.with_name(f"{universe.name}.before-restore-{stamp}")
    if universe.exists():
        for suffix in ("", "-wal", "-shm"):
            current = universe.with_name(universe.name + suffix)
            if current.exists():
                current.rename(aside.with_name(aside.name + suffix))
    shutil.copy2(backup, universe)
    return aside
