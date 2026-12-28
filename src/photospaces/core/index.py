"""SQLite index of the POC: a cache, read once, no longer written.

What a scan found (sizes, dates, dimensions, camera) is kept in the universe
since 2026-12-28 (core/library, trait ``Read`` of a ``File``): a disk away
with the cache emptied still shows its photos. The index's tables are left
as they are: what they hold is taken up once per folder (the ★ of the POC,
``Library._take_up_poc_favorites``; what was read of the files,
``_take_up_index``), then never read again.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from .elements import Element, kind_for
from .thumbnails import default_cache_dir

SCHEMA_VERSION = 5  # 3: width and height (proportions for the displays); 4: camera (outings);
# 5: the original a version comes from (core/versions).

_SCHEMA = """
CREATE TABLE elements (
    path     TEXT PRIMARY KEY,
    root     TEXT NOT NULL,
    size     INTEGER NOT NULL,
    mtime    REAL NOT NULL,
    added    REAL NOT NULL,
    taken_at TEXT,
    date_read INTEGER NOT NULL,
    width    INTEGER,
    height   INTEGER,
    camera   TEXT,
    derived  TEXT
);
CREATE INDEX elements_root ON elements(root);
-- The ★ mark. User data kept here until XMP (xmp:Rating) is handled.
CREATE TABLE favorites (
    path TEXT PRIMARY KEY,
    root TEXT NOT NULL
);
"""


def default_index_path() -> Path:
    return default_cache_dir() / "index.sqlite"


class Index:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or default_index_path())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._db = self._open()

    def _open(self) -> sqlite3.Connection:
        try:
            return self._connect()
        except sqlite3.DatabaseError:
            # A cache: if it is damaged, start again from scratch.
            for suffix in ("", "-wal", "-shm"):
                Path(f"{self.path}{suffix}").unlink(missing_ok=True)
            return self._connect()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version != SCHEMA_VERSION:
                with db:
                    db.execute("DROP TABLE IF EXISTS elements")
                    db.execute("DROP TABLE IF EXISTS favorites")
                    db.executescript(_SCHEMA)
                    db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        except sqlite3.DatabaseError:
            db.close()
            raise
        return db

    def close(self) -> None:
        self._db.close()

    # -- reading: taken up once (core/library) ---------------------------------

    def load(self, root: Path) -> list[tuple[Element, bool]]:
        """What the POC's index found in a root, each with « capture date already read »:
        taken up once into the universe (``Library._take_up_index``)."""
        rows = self._db.execute(
            "SELECT path, size, mtime, added, taken_at, date_read, width, height, camera, derived "
            "FROM elements WHERE root = ?",
            (str(root),),
        )
        found = []
        for path_text, size, mtime, added, taken_at, date_read, width, height, camera, derived in rows:
            path = Path(path_text)
            element = Element(
                path=path,
                root=Path(root),
                name=path.name,
                kind=kind_for(path),
                size=size,
                mtime=mtime,
                added=added,
                taken_at=datetime.fromisoformat(taken_at) if taken_at else None,
                width=width,
                height=height,
                camera=camera,
                derived_from=derived,
            )
            found.append((element, bool(date_read)))
        return found

    def load_favorites(self, root: Path) -> set[Path]:
        rows = self._db.execute("SELECT path FROM favorites WHERE root = ?", (str(root),))
        return {Path(path) for (path,) in rows}

    # -- writing (tests: the POC's ★ as it kept them) ------------------------

    def set_favorites(self, root: Path, paths: Iterable[Path], favorite: bool) -> None:
        with self._db:
            if favorite:
                self._db.executemany(
                    "INSERT OR IGNORE INTO favorites VALUES (?, ?)",
                    ((str(p), str(root)) for p in paths),
                )
            else:
                self._db.executemany(
                    "DELETE FROM favorites WHERE path = ?", ((str(p),) for p in paths)
                )
