"""Recognisers (docs/05, A16): analyses of the photos that propose links
to subjects. Each kind is a class derived from ``Recogniser`` (faces,
objects); the application makes its recognisers, each with its cache, and
gives them to the controller in a ``Recognition`` (no registry: what is
offered is what was made).

A recogniser declares what differs, the rest is shared here:

- its models (``Model``: a file, where to get it, its fingerprint), downloaded
  once into the user's cache after the person's yes (``fetch_models``);
- a finder (``finder(folder)``): the models loaded, ``find(path)`` for one
  photo. It is made in the worker thread at its first photo and let go at
  the end of the analysis: in memory only while it runs;
- its cache (an ``AnalysisCache``): by file (path, size, modification
  time, the analysis's version), thrown away and found again.

What it finds is a computation, never the person's work: it becomes a fact
of the universe when the person confirms it (core/people.py, core/things.py).
No Qt; numpy and OpenCV only to analyse (the optional dependency « faces »).
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path
from typing import TYPE_CHECKING

from .elements import RAW_EXTENSIONS

if TYPE_CHECKING:
    from .elements import Element

ZOO = "https://github.com/opencv/opencv_zoo/raw/main/models/"


@dataclass(frozen=True)
class Model:
    file: str
    url: str
    sha256: str
    size: int  # Bytes: what the person is told before downloading.


def models_dir(cache_dir: Path | None = None) -> Path:
    """Where the models are kept: the user's cache, never next to the photos."""
    if cache_dir is None:
        from .thumbnails import default_cache_dir
        cache_dir = default_cache_dir()
    return cache_dir / "models"


def missing_models(folder: Path, models: Iterable[Model]) -> list[Model]:
    return [m for m in models if not (folder / m.file).is_file()]


def fetch_models(folder: Path, models: Iterable[Model], opener: Callable | None = None,
                 progress: Callable[[int, int], None] | None = None) -> None:
    """Download the models not there yet, each checked against its
    fingerprint before it is put in place (under a « .partiel » name until
    then): a broken download leaves nothing behind."""
    import urllib.request
    opener = opener or urllib.request.urlopen
    folder.mkdir(parents=True, exist_ok=True)
    wanted = missing_models(folder, models)
    total, done = sum(m.size for m in wanted), 0
    for model in wanted:
        partial = folder / (model.file + ".partiel")
        digest = hashlib.sha256()
        try:
            with opener(model.url) as response, open(partial, "wb") as out:
                while chunk := response.read(1 << 16):
                    digest.update(chunk)
                    out.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
            if digest.hexdigest() != model.sha256:
                raise OSError(f"{model.file}: not the expected file")
            partial.replace(folder / model.file)
        finally:
            partial.unlink(missing_ok=True)


class AnalysisCache:
    """What an analysis found, by file: a changed file, or a new version of
    the analysis, is looked at again. A cache: thrown away, it is found
    again. Used on the main thread; the workers only compute. A recogniser's
    cache says how it keeps its results (``_tables``, ``_keep``)."""

    version = 1
    _tables = ""  # Its own tables (SQL); « analysed » is shared.

    def __init__(self, path: Path | None = None) -> None:
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path) if path else ":memory:")
        self.db.executescript(
            "CREATE TABLE IF NOT EXISTS analysed (path TEXT PRIMARY KEY, size INTEGER, mtime REAL,"
            " version INTEGER);" + self._tables)
        if self.db.execute("PRAGMA user_version").fetchone()[0] < 1:
            with self.db:  # Noted as unreadable before 2026-12-29, when raw files were not read (core/raw).
                self.db.executemany("DELETE FROM analysed WHERE lower(path) LIKE ?",
                                    [(f"%{extension}",) for extension in sorted(RAW_EXTENSIONS)])
                self.db.execute("PRAGMA user_version = 1")
        self.changes = 0  # Batches put in this session: what reads it can tell it changed.

    def pending(self, elements: Iterable[Element]) -> list[Element]:
        """The photos not analysed yet, or changed since."""
        known = {p: (s, m, v) for p, s, m, v in self.db.execute("SELECT * FROM analysed")}
        return [e for e in elements if e.kind.value == "photo"
                and known.get(str(e.path)) != (e.size, e.mtime, self.version)]

    def put(self, batch: Iterable[tuple[Element, object]]) -> None:
        """Results of the workers (None: unreadable, not looked at again)."""
        with self.db:
            for element, found in batch:
                path = str(element.path)
                self.db.execute("INSERT OR REPLACE INTO analysed VALUES (?, ?, ?, ?)",
                                (path, element.size, element.mtime, self.version))
                self._keep(path, found)
        self.changes += 1

    def _keep(self, path: str, found) -> None:
        raise NotImplementedError

    def seen(self, element: Element) -> bool:
        """This photo was analysed, as it is now."""
        row = self.db.execute("SELECT * FROM analysed WHERE path = ?", (str(element.path),)).fetchone()
        return row is not None and tuple(row[1:]) == (element.size, element.mtime, self.version)

    def analysed(self) -> int:
        return self.db.execute("SELECT count(*) FROM analysed").fetchone()[0]


class Recogniser:
    """One kind of recognition, with its cache. ``key``: its name;
    ``label``: the kind of tag it proposes (« Personnes », « Objets »);
    ``what``: the band's words while it runs; ``batch``: photos per batch of
    results (fewer when each is long)."""

    key = ""
    label = ""
    proposes_to = ""  # The kind of tag it proposes to (core/tags.TagKind.key): it does not define it.
    what = ""
    verb = ""  # The action that starts it (« Reconnaître les visages »).
    models: tuple[Model, ...] = ()
    batch = 4

    def __init__(self, cache: AnalysisCache) -> None:
        self.cache = cache

    @property
    def provenance(self) -> str:
        """What a fact confirmed from its proposals keeps (``by``): it and its analysis's version."""
        return f"{self.key}:{self.cache.version}"

    def finder(self, folder: Path):
        """The models loaded (in a worker thread): ``find(path)``."""
        raise NotImplementedError

    def missing(self, folder: Path) -> list[Model]:
        return missing_models(folder, self.models)


class Recognition:
    """The recognisers the application made, and the folder of their models."""

    def __init__(self, models: Path, recognisers: Iterable[Recogniser]) -> None:
        self.models = models
        self._recognisers = {r.key: r for r in recognisers}

    def __iter__(self):
        return iter(self._recognisers.values())

    def get(self, key: str) -> Recogniser | None:
        return self._recognisers.get(key)

    def missing(self, key: str) -> int:
        """Bytes still to download before ``key`` can run (0: ready)."""
        recogniser = self.get(key)
        return sum(m.size for m in recogniser.missing(self.models)) if recogniser else 0

    @staticmethod
    def available() -> bool:
        """The libraries an analysis needs are installed (« faces »); not loaded to
        know it: half of what the application would read to start."""
        return find_spec("cv2") is not None and find_spec("numpy") is not None
