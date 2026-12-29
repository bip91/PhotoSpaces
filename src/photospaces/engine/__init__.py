"""The object engine (docs/05-architecture.md): types, traits, roles,
objects and links on SQLite, one write path, a journal, backups.
Must never import Qt, nor ``photospaces.core`` (core will build on it)."""

from __future__ import annotations

from pathlib import Path

from .backup import BackupError, BackupPolicy, backup_now, backups, maybe_backup, prune, restore
from .engine import (
    SCHEMA_VERSION, ConflictError, EffectError, EffectHandler, Engine, EngineError, IrreversibleError, Link,
    ALSO_IN, NewerUniverseError, Obj, Outcome, current_author,
)
from .media import (Known, file_at, files_said, forget, known_files, mount_of, mounted, mounts, rebase, register,
                    say, volume_for)
from .model import Field, LinkType, ObjectType, Provenance, Role, Schema, SchemaError, Trait
from .photos import photo_schema

UNIVERSE_FILE = "universe.sqlite"
CACHE_FILE = "universe-cache.sqlite"
BACKUP_FOLDER = "backups"


def open_universe(data_dir: Path, cache_dir: Path, schema: Schema | None = None) -> Engine:
    """The person's universe as seen from here: its database in the data
    folder (the user's work), its projections in the cache folder (disposable)."""
    data_dir, cache_dir = Path(data_dir), Path(cache_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    return Engine(data_dir / UNIVERSE_FILE, cache_dir / CACHE_FILE, schema or photo_schema())


def memory_universe(schema: Schema | None = None) -> Engine:
    """A universe that lives in memory only: tests and trials."""
    return Engine(Path(":memory:"), Path(":memory:"), schema or photo_schema())


def default_backup_policy(data_dir: Path) -> BackupPolicy:
    return BackupPolicy(Path(data_dir) / BACKUP_FOLDER)


__all__ = [
    "ALSO_IN", "BACKUP_FOLDER", "CACHE_FILE", "SCHEMA_VERSION", "UNIVERSE_FILE", "BackupError", "BackupPolicy",
    "ConflictError", "EffectError", "EffectHandler", "Engine", "EngineError", "IrreversibleError",
    "Outcome", "Field", "Known", "Link", "LinkType", "NewerUniverseError", "Obj",
    "ObjectType", "Provenance", "Role", "Schema", "SchemaError", "Trait", "backup_now", "backups", "prune",
    "current_author", "default_backup_policy", "file_at", "files_said", "forget", "known_files", "maybe_backup", "memory_universe",
    "mount_of", "mounted", "mounts", "open_universe", "rebase", "photo_schema", "register", "restore", "say", "volume_for",
]
