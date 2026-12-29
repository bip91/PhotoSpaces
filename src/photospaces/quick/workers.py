"""Background work: thumbnails, folder scans, capture dates, analyses.

Workers only read files and return results through signals; the library
is changed on the main thread only.
"""

from __future__ import annotations

from collections import OrderedDict
import os
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QImage, QPixmap

from photospaces.core import ThumbnailCache
from photospaces.core.sidecar import ours_beside
from photospaces.core import exif
from photospaces.core.elements import is_decodable

DATE_BATCH = 200
UNMOUNT_S = 2.0  # A disk pulled out: its files fail at once, its folder goes a moment later.


def unread(path: Path) -> None:
    """Nothing could be read of this photo: is it the photo, or its disk being
    pulled out? Reading fails before the folder goes: wait for it to go, so that
    the main thread can tell (``Controller._lost``)."""
    if not os.path.exists(path):
        return
    try:
        with open(path, "rb") as file:
            while file.read(1 << 20):
                pass
    except OSError:
        time.sleep(UNMOUNT_S)


class _ThumbSignals(QObject):
    done = Signal(str, QImage)


class _ThumbJob(QRunnable):
    def __init__(self, cache: ThumbnailCache, path: Path, signals: _ThumbSignals) -> None:
        super().__init__()
        self.cache, self.path, self.signals = cache, path, signals

    def run(self) -> None:
        thumb = self.cache.get(self.path)
        image = QImage(str(thumb)) if thumb else QImage()
        self.signals.done.emit(str(self.path), image)


class ThumbnailLoader(QObject):
    """Thumbnails on demand: the most recently asked is made first."""

    ready = Signal(object)  # Path

    def __init__(self, cache: ThumbnailCache, capacity: int = 3000, parent=None) -> None:
        super().__init__(parent)
        self.cache = cache
        self.capacity = capacity
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(max(2, QThreadPool.globalInstance().maxThreadCount() - 1))
        self._pixmaps: OrderedDict[Path, QPixmap | None] = OrderedDict()
        self._pending: set[Path] = set()
        self._priority = 0
        self._signals = _ThumbSignals()
        self._signals.done.connect(self._on_done)

    def pixmap(self, path: Path) -> QPixmap | None:
        """The thumbnail if ready; otherwise None, and it is requested."""
        if path in self._pixmaps:
            self._pixmaps.move_to_end(path)
            return self._pixmaps[path]
        if path not in self._pending:
            self._pending.add(path)
            self._priority = min(self._priority + 1, 2**30)
            self.pool.start(_ThumbJob(self.cache, path, self._signals), self._priority)
        return None

    def peek(self, path: Path) -> QPixmap | None:
        """The thumbnail if ready, without asking for it."""
        return self._pixmaps.get(path)

    def is_failed(self, path: Path) -> bool:
        return path in self._pixmaps and self._pixmaps[path] is None

    def cancel_pending(self) -> None:
        """Forget queued requests (e.g. when the view changes)."""
        self.pool.clear()
        self._pending.clear()

    def wait(self, msecs: int = -1) -> bool:
        return self.pool.waitForDone(msecs)

    def _on_done(self, path_text: str, image: QImage) -> None:
        path = Path(path_text)
        self._pending.discard(path)
        self._pixmaps[path] = None if image.isNull() else QPixmap.fromImage(image)
        while len(self._pixmaps) > self.capacity:
            self._pixmaps.popitem(last=False)
        self.ready.emit(path)


class _ScanSignals(QObject):
    scanned = Signal(object, object, object)  # root, list of (path, stat), our sidecars read (core/sidecar)


class ScanJob(QRunnable):
    """Lists an opened folder's files through its access point (core/access)."""

    def __init__(self, access) -> None:
        super().__init__()
        self.access = access
        self.root = access.root
        self.signals = _ScanSignals()

    def run(self) -> None:
        sidecars: list[Path] = []
        files = list(self.access.files(sidecars))
        self.signals.scanned.emit(self.root, files, ours_beside(sidecars))


class _DateSignals(QObject):
    batch = Signal(object)  # list of (path, datetime | None)
    finished = Signal()


class DatesJob(QRunnable):
    def __init__(self, paths: list[Path]) -> None:
        super().__init__()
        self.paths = paths
        self.cancelled = False
        self.signals = _DateSignals()

    def run(self) -> None:
        batch = []
        for path in self.paths:
            if self.cancelled:
                break
            header = exif.read_header(path)  # Date and size: one opening.
            if header.size is None and is_decodable(path):  # Not a video: gigabytes.
                unread(path)
            batch.append((path, header.taken_at, header.size, header.camera, header.derived_from))
            if len(batch) >= DATE_BATCH:
                self.signals.batch.emit(batch)
                batch = []
        if batch:
            self.signals.batch.emit(batch)
        self.signals.finished.emit()


COMPUTE_BATCH = 50


class _ComputeSignals(QObject):
    batch = Signal(object)  # list of (path, value)
    finished = Signal()


class ComputeJob(QRunnable):
    """An analysis (core/origins.Computed): ``compute(path)`` for each file,
    in a worker thread; the results go back by batches, applied on the
    main thread."""

    def __init__(self, compute, paths: list[Path], batch: int = COMPUTE_BATCH) -> None:
        super().__init__()
        self.compute = compute
        self.paths = paths
        self.size = batch  # Results per batch: fewer when each is long to work out.
        self.cancelled = False
        self.signals = _ComputeSignals()

    def run(self) -> None:
        batch = []
        for path in self.paths:
            if self.cancelled:
                break
            batch.append((path, self.compute(path)))
            if len(batch) >= self.size:
                self.signals.batch.emit(batch)
                batch = []
        if batch:
            self.signals.batch.emit(batch)
        release = getattr(self.compute, "release", None)
        if release is not None:  # Models out of memory as soon as the analysis ends.
            release()
        self.signals.finished.emit()


class LazyFinder:
    """A recogniser's finder (core/recognition) made in the worker thread at
    its first photo (OpenCV's objects stay in the thread that made them),
    let go when the job ends: the models are in memory only while they run.
    One per job. ``before()``: called before each photo (what is on screen is read
    first); ``after(path, found)``: told what was found, in the same thread."""

    def __init__(self, recogniser, models: Path, before=None, after=None) -> None:
        self.before = before
        self.after = after
        self.recogniser = recogniser
        self.models = models
        self._finder = None

    def release(self) -> None:
        self._finder = None

    def __call__(self, path: Path):
        if self._finder is None:
            self._finder = self.recogniser.finder(self.models)
        if self.before is not None:
            self.before()
        try:
            found = self._finder.find(path)
        except Exception:  # A file the models cannot read: looked at as unreadable.
            found = None
        if found is None:
            if is_decodable(path):  # A raw file is never read: nothing to wonder.
                unread(path)
            return None
        if self.after is not None:
            try:
                self.after(path, found)
            except Exception as error:  # A full disk: what was found is not lost for a picture.
                print(f"{path} : {error}", file=sys.stderr)
        return found


class _FetchSignals(QObject):
    progress = Signal(int, int)
    finished = Signal(str)  # "" when done, else what went wrong.


class FetchJob(QRunnable):
    """Download a recogniser's models (core/recognition.fetch_models) in a worker thread."""

    def __init__(self, folder: Path, models) -> None:
        super().__init__()
        self.folder = folder
        self.models = tuple(models)
        self.signals = _FetchSignals()

    def run(self) -> None:
        from photospaces.core.recognition import fetch_models
        try:
            fetch_models(self.folder, self.models, progress=self.signals.progress.emit)
        except Exception as error:  # Network, disk: said to the person, nothing left behind.
            self.signals.finished.emit(str(error) or type(error).__name__)
            return
        self.signals.finished.emit("")
