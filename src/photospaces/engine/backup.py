"""Backups of the universe: the engine is the truth (docs/05, A10), so its
database is copied regularly, over several generations, and every copy is
checked before it counts.

A backup is a complete SQLite database, made by SQLite's online backup from
the open connection: consistent even while the application runs. Nothing is
ever destroyed by a restore: the database it replaces is kept aside.
"""

from __future__ import annotations

import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

PREFIX = "universe-"
SUFFIX = ".sqlite"
STAMP = "%Y%m%d-%H%M%S"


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


def _taken_at(path: Path) -> datetime:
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
    folder.mkdir(parents=True, exist_ok=True)
    base = f"{PREFIX}{(now or datetime.now()).strftime(STAMP)}"
    target, i = folder / f"{base}{SUFFIX}", 1
    while target.exists():  # Two backups in the same second.
        target, i = folder / f"{base}_{i}{SUFFIX}", i + 1
    partial = target.with_name(target.name + ".part")
    copy = sqlite3.connect(partial)
    try:
        engine.db.backup(copy, name="main")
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


def maybe_backup(engine, policy: BackupPolicy, now: datetime | None = None) -> Path | None:
    """Back up when there is none yet, or when the latest is older than
    ``policy.every`` and the universe changed since. Called at opening and
    at closing."""
    now = now or datetime.now()
    existing = backups(policy.folder)
    if existing:
        latest = existing[-1]
        if now - _taken_at(latest) < policy.every:
            return None
        if _last_operation(latest) == engine.last_operation():
            return None
    path = backup_now(engine, policy.folder, now)
    prune(policy.folder, policy.keep)
    return path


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
