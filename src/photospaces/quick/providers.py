"""Images for the QML page: thumbnails, photos shown large, the bar's icons."""

from __future__ import annotations

import hashlib
import math
import os
import threading
import time
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPixmap
from PySide6.QtQuick import QQuickImageProvider

from photospaces.core import ThumbnailCache
from photospaces.quick import icons


class ThumbKeys:
    """A number per file, for the thumbnails' addresses (image://thumb/<n>):
    the same photo keeps its number from view to view, so Qt's cache serves it."""

    def __init__(self) -> None:
        self._keys: dict[Path, int] = {}
        self.paths: list[Path] = []
        self.recipe_of = None  # path -> Recipe, given by the page (core/edits.EditStore.shown).
        self.recipes: dict[tuple[int, str], object] = {}  # Read on the main thread, used in Qt's.
        # path -> core/thumbnails.Stamp of a file whose disk is unplugged, given by the
        # page; by number, read on the main thread, for its thumbnail kept in the cache.
        self.stamp_of = None
        self.stamps: dict[int, object] = {}
        self.made: set[str] = set()  # Addresses whose thumbnail ThumbMaker made (main thread).

    def address(self, path: Path, later: bool = False) -> str:
        """« image://thumb/<n> », or « …/<n>/<digest> » for a photo edited:
        its thumbnail as edited, a new address when the recipe changes.
        ``later`` (the grid's): « …~ » while the thumbnail has not been seen
        made, which the provider does not wait for (ThumbMaker)."""
        address = self._address(path)
        return address + "~" if later and address not in self.made else address

    def picture(self, member, later: bool = False) -> str:
        """A member's picture: its photo's thumbnail, or the part of it it
        is (a face: « image://face/<n>/<box> », its extract)."""
        region = member.region
        if region is None:
            return self.address(member.element.path, later)
        x, y, w, h = region
        address = f"image://face/{self._numbered(member.element.path)}/{x:.4f},{y:.4f},{w:.4f},{h:.4f}"
        return address + "~" if later and address not in self.made else address

    def _numbered(self, path: Path) -> int:
        """Its number; what is known of the file noted, if its disk is unplugged."""
        n = self(path)
        stamp = self.stamp_of(path) if self.stamp_of is not None else None
        if stamp is not None:
            self.stamps[n] = stamp
        else:
            self.stamps.pop(n, None)
        return n

    def _address(self, path: Path) -> str:
        n = self._numbered(path)
        recipe = self.recipe_of(path) if self.recipe_of is not None else None
        if recipe is not None:
            recipe = recipe.without("resize")
        if recipe is None or not recipe.digest:
            return f"image://thumb/{n}"
        if len(self.recipes) > 5000:
            self.recipes = dict(list(self.recipes.items())[-1000:])
        self.recipes[(n, recipe.digest)] = recipe
        return f"image://thumb/{n}/{recipe.digest}"

    def __call__(self, path: Path) -> int:
        key = self._keys.get(path)
        if key is None:
            key = self._keys[path] = len(self.paths)
            self.paths.append(path)
        return key


# What reading a thumbnail costs, pretended for photos that do not exist (--synthetic):
# a cached one by default; PHOTOSPACES_THUMB_MS=60 for thumbnails still to make.
SYNTHETIC_COST = float(os.environ.get("PHOTOSPACES_THUMB_MS", "2")) / 1000


class _Turn(QRunnable):
    """A worker's turn: it makes whichever thumbnail is most wanted now."""

    def __init__(self, maker: ThumbMaker) -> None:
        super().__init__()
        self.maker = maker

    def run(self) -> None:
        taken = self.maker.take()
        if taken is None:
            return
        address, read = taken
        try:
            read()
        finally:
            self.maker.done(address)


AHEAD_AT_ONCE = 1  # Made ahead at the same time: the disk is left to what is on screen.


class ThumbMaker(QObject):
    """Makes the thumbnails the grid asked for and the cache did not have,
    in a pool of its own: those of the rows on screen first (``seen``), then
    the last asked (the margin Qt prepares around the screen is asked after
    the screen: the last asked first served it before the tiles one looks
    at); says every 15 ms those made, and the grid asks for them again
    (ThumbKeys.made). Qt reads an image provider's images one at a time:
    one thumbnail to make (from the original, 50 to 300 ms; 13 % of ~/Images
    had none) held up all the tiles behind it."""

    made = Signal(list)  # Addresses (without « ~ »), on the main thread.
    _batch = Signal()

    def __init__(self, keys: ThumbKeys, parent=None) -> None:
        super().__init__(parent)
        self.keys = keys
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(max(2, QThreadPool.globalInstance().maxThreadCount() // 2))
        self._lock = threading.Lock()
        self._waiting: dict[str, object] = {}  # Address → read, in the order asked.
        self._busy: set[str] = set()  # Being made: never twice at once.
        self._ahead: dict[str, object] = {}  # To make when nothing is asked (``ahead``), in order.
        self._ahead_busy: set[str] = set()
        self._seen: frozenset[str] = frozenset()  # On screen now (the grid says).
        self._done: list[str] = []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(15)  # About a frame: made ones come together, without waiting.
        self._timer.timeout.connect(self._say)
        self._batch.connect(self._timer.start, Qt.ConnectionType.QueuedConnection)

    def ask(self, address: str, read) -> None:
        """Make the thumbnail of ``address`` by ``read()`` (any thread)."""
        with self._lock:
            if address in self._waiting or address in self._busy:
                return
            self._waiting[address] = read
        self.pool.start(_Turn(self))

    def seen(self, addresses) -> None:
        """The thumbnails on screen now: made before any other (main thread)."""
        self._seen = frozenset(addresses)

    def wait_quiet(self, seconds: float = 3.0) -> None:
        """An analysis lets what is on screen be read first, for a while at most
        (its own thread): on an external disk each slows the other tenfold."""
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            with self._lock:
                if self._seen.isdisjoint(self._waiting) and self._seen.isdisjoint(self._busy):
                    return
            time.sleep(0.05)

    def ahead(self, reads: dict) -> None:
        """What will be asked soon (address → read): made while nothing is asked,
        ``AHEAD_AT_ONCE`` at a time; in place of what was said before."""
        with self._lock:
            self._ahead = {a: read for a, read in reads.items() if a not in self._busy and a not in self._waiting}
        for _ in range(AHEAD_AT_ONCE):
            self.pool.start(_Turn(self))

    def take(self) -> tuple[str, object] | None:
        """The most wanted: one on screen, else the last asked, else one ahead (a worker's thread)."""
        with self._lock:
            if not self._waiting:
                if not self._ahead or len(self._ahead_busy) >= AHEAD_AT_ONCE:
                    return None
                address = next(iter(self._ahead))
                self._busy.add(address)
                self._ahead_busy.add(address)
                return address, self._ahead.pop(address)
            seen = self._seen
            address = next((a for a in reversed(self._waiting) if a in seen), None) \
                or next(reversed(self._waiting))
            read = self._waiting.pop(address)
            self._busy.add(address)
        return address, read

    def done(self, address: str) -> None:
        with self._lock:
            self._busy.discard(address)
            self._ahead_busy.discard(address)
            self._done.append(address)
            first = len(self._done) == 1
            more = bool(self._ahead)
        if more:
            self.pool.start(_Turn(self))
        if first:
            self._batch.emit()  # To the main thread: the timer starts there.

    def _say(self) -> None:
        with self._lock:
            done, self._done = self._done, []
        self.keys.made.update(done)
        self.made.emit(done)

    def stop(self) -> None:
        with self._lock:
            self._waiting.clear()
            self._ahead.clear()
        self.pool.clear()
        self.pool.waitForDone()


# What the grid shows for a thumbnail on its way: nothing (the tile's own colour).
_WAITING = QImage(1, 1, QImage.Format.Format_ARGB32)
_WAITING.fill(0)


class Thumbnails(QQuickImageProvider):
    """Asked by the grid's Image items with asynchronous: true: Qt then calls
    this from its own loading thread, never from the main one, one image at a
    time. « <n>~ » (the grid's): the thumbnail if it is already made, else
    nothing for now, and ``maker`` makes it."""

    def __init__(self, keys: ThumbKeys, cache: ThumbnailCache, synthetic: bool = False,
                 maker: ThumbMaker | None = None) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image,
                         QQuickImageProvider.Flag.ForceAsynchronousImageLoading)
        self.keys = keys
        self.cache = cache
        self.synthetic = synthetic  # Photos that do not exist: a colour each.
        self.maker = maker

    def requestImage(self, id_, size, requested):
        later = id_.endswith("~") and self.maker is not None
        image = self._later(id_[:-1]) if later else self._read(id_.rstrip("~"))
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image

    def _later(self, id_: str) -> QImage:
        found = self._kept(id_)
        if found is not None:
            return found
        self.maker.ask(f"image://thumb/{id_}", lambda: self._read(id_))
        return _WAITING

    def _kept(self, id_: str) -> QImage | None:
        """The thumbnail if made, without making it; None if not."""
        try:
            n, _, digest = id_.partition("/")
            n = int(n)
            path = self.keys.paths[n]
        except (ValueError, IndexError):
            return QImage()
        if self.synthetic:
            return None if SYNTHETIC_COST > 0.005 else self._read(id_)  # Pretend: to make, or kept.
        recipe = self.keys.recipes.get((n, digest)) if digest else None
        thumb = self.cache.kept(path, recipe, self.keys.stamps.get(n))
        return QImage(str(thumb)) if thumb else None

    def _read(self, id_: str) -> QImage:
        """The thumbnail, made if need be."""
        try:
            n, _, digest = id_.partition("/")
            n = int(n)
            path = self.keys.paths[n]
        except (ValueError, IndexError):
            return QImage()
        if self.synthetic:
            image = QImage(240, 180, QImage.Format.Format_RGB32)
            digest = hashlib.md5(str(path).encode()).digest()
            image.fill(QColor.fromHsv(digest[0] * 360 // 256, 40 + digest[1] % 50,
                                      150 + digest[2] % 70))
            made = f"image://thumb/{id_}" in self.keys.made  # Then kept: read back.
            time.sleep(0.002 if made else SYNTHETIC_COST)
            return image
        recipe = self.keys.recipes.get((n, digest)) if digest else None
        thumb = self.cache.get(path, recipe, self.keys.stamps.get(n))
        return QImage(str(thumb)) if thumb else QImage()


LARGE_SIDE = 2400  # A photo shown large, at most, when the frame's size is not said.


class LargeImages(QQuickImageProvider):
    """Photos as shown in the big view: upright, with their recipe
    (core/edits.render), at the size the frame asks. « image://large/<n>/<v> »:
    ``n`` the file's number (ThumbKeys), ``v`` its recipe's, so a new recipe
    is a new address. The recipe is read on the main thread (``address``):
    the universe is not read from Qt's loading threads."""

    def __init__(self, keys: ThumbKeys, synthetic: bool = False) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image,
                         QQuickImageProvider.Flag.ForceAsynchronousImageLoading)
        self.keys = keys
        self.synthetic = synthetic
        self._recipes: dict[tuple[int, str], object] = {}
        # Where a photo whose disk is unplugged is shown from: its kept thumbnail.
        self.thumbnails = None  # core/thumbnails.ThumbnailCache, given by the application.
        self._stamps: dict[int, object] = {}
        self.want = lambda path: None  # Told of each photo shown from its thumbnail (quick/fetching).

    def address(self, path: Path, recipe) -> str:
        """By the file and its recipe: one photo can show with several (the
        retouching's effects side by side, before and after)."""
        n, v = self.keys(path), f"{hash(recipe) & 0xFFFFFF:x}"
        stamp = self.keys.stamp_of(path) if self.keys.stamp_of is not None else None
        if stamp is not None:
            v += "-t"  # Shown from its thumbnail: another address once its file is here.
            self.want(path)
        if len(self._recipes) > 2000:  # The ones asked lately are enough.
            self._recipes = dict(list(self._recipes.items())[-500:])
        self._recipes[(n, v)] = recipe
        if stamp is not None:
            self._stamps[n] = stamp
        else:
            self._stamps.pop(n, None)
        return f"image://large/{n}/{v}"

    def requestImage(self, id_, size, requested):
        from photospaces.core.edits import Recipe, render
        try:
            n, v = id_.split("/")[:2]
            n = int(n)
            path = self.keys.paths[n]
        except (ValueError, IndexError):
            return QImage()
        side = max(requested.width(), requested.height()) if requested is not None else 0
        side = side if side > 0 else LARGE_SIDE
        if self.synthetic:
            image = QImage(side * 4 // 3, side, QImage.Format.Format_RGB32)
            digest = hashlib.md5(str(path).encode()).digest()
            image.fill(QColor.fromHsv(digest[0] * 360 // 256, 40 + digest[1] % 50,
                                      150 + digest[2] % 70))
        else:
            recipe = self._recipes.get((n, v), Recipe())
            stamp = self._stamps.get(n)
            rendered = render(path, side, recipe) if stamp is None else None
            if rendered is None:
                # Its disk unplugged: the thumbnail kept, as edited, rather than nothing.
                thumb = (self.thumbnails.get(path, recipe, stamp)
                         if stamp is not None and self.thumbnails is not None else None)
                image = QImage(str(thumb)) if thumb else QImage()
            else:
                picture, _ = rendered
                image = QImage(picture.tobytes(), picture.width, picture.height, 3 * picture.width,
                               QImage.Format.Format_RGB888).copy()
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image


class Icons(QQuickImageProvider):
    """Icons drawn by quick/icons.py: « image://icon/trash/#8E3A17 »."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Pixmap)

    def requestPixmap(self, id_, size, requested):
        name, _, colour = id_.partition("/")
        # At the size it is shown, on this screen: drawn once, never shrunk (thin lines blurred).
        ratio = QGuiApplication.instance().devicePixelRatio() if QGuiApplication.instance() else 1
        side = math.ceil(requested.width() * ratio) if requested.width() > 0 else 56
        pixmap = QPixmap(side, side)
        pixmap.fill(Qt.GlobalColor.transparent)
        draw = getattr(icons, name, None)
        if draw is not None:
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            edge = side / 28
            draw(painter, QRectF(edge, edge, side - 2 * edge, side - 2 * edge), QColor(colour or "black"))
            painter.end()
        if size is not None:
            size.setWidth(side)
            size.setHeight(side)
        return pixmap


FACE_SIDE = 160  # A face's picture, when its frame does not say.
READ_AT_ONCE = 2  # Photos read again for their faces: an external disk gives less with four (measured 2026-12-29).
FACE_MARGIN = 1.7  # The face and some of the head and hair around it.


# The photos read for their faces, the last few: the faces of one photo (the
# sheet shows them together, a group of faces often comes from one outing)
# share one reading instead of one each (~180 ms, measured 2026-12-20).
_READ_KEPT = 4
_read: OrderedDict = OrderedDict()  # Path → the upright photo, as large as read.
_read_lock = threading.Lock()
_path_locks: dict[Path, threading.Lock] = {}


def _upright(path: Path, need: int):
    """The upright photo, at least ``need`` pixels on its short side if it
    has them; read once for the faces asked together (Qt's loading threads)."""
    from PIL import ImageOps

    from photospaces.core.imaging import opened
    with _read_lock:
        lock = _path_locks.setdefault(path, threading.Lock())
    with lock:  # A second face of the same photo waits for the first reading.
        with _read_lock:
            kept = _read.get(path)
            if kept is not None and (min(kept.size) >= need or kept.info.get("whole")):
                _read.move_to_end(path)
                return kept
        with opened(path) as image:
            image.draft("RGB", (need, need))
            upright = ImageOps.exif_transpose(image).convert("RGB")
            upright.info["whole"] = upright.size == image.size  # Nothing larger to read.
        with _read_lock:
            _read[path] = upright
            _read.move_to_end(path)
            while len(_read) > _READ_KEPT:
                _read.popitem(last=False)
        return upright


def face_picture(path: Path, region: tuple[float, float, float, float], side: int):
    """A square around a face (``region`` in parts of the upright photo),
    ``side`` pixels: a Pillow image, or None if the photo cannot be read.
    The photo is read only as large as the face needs (``draft``), once for
    the faces of one photo asked together."""
    from PIL import Image

    x, y, w, h = region
    need = int(side / max(min(w, h) * FACE_MARGIN, 0.01))
    try:
        upright = _upright(path, need)
    except Exception:
        return None
    width, height = upright.size
    span = min(max(w * width, h * height) * FACE_MARGIN, width, height)
    left = min(max((x + w / 2) * width - span / 2, 0), width - span)
    top = min(max((y + h / 2) * height - span / 2, 0), height - span)
    return upright.resize((side, side), Image.Resampling.LANCZOS, box=(left, top, left + span, top + span))


class FaceImages(QQuickImageProvider):
    """A face, cut from its photo: « image://face/<n>/<x>,<y>,<w>,<h> »
    (``n`` the file's number, ThumbKeys; the region in the address, so
    nothing is read from the cache of faces in Qt's loading threads). Kept
    on disk once cut, with a cache (core/thumbnails.ThumbnailCache.face).
    « …~ » (the grid's): if already cut, else nothing for now and ``maker``
    cuts it (as Thumbnails: each reads a whole photo, and those of the rows
    scrolled past held up those on screen, seconds long; 2026-12-29)."""

    def __init__(self, keys: ThumbKeys, cache: ThumbnailCache | None = None,
                 maker: ThumbMaker | None = None) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image,
                         QQuickImageProvider.Flag.ForceAsynchronousImageLoading)
        self.keys = keys
        self.cache = cache
        self.maker = maker
        self._reading = threading.BoundedSemaphore(READ_AT_ONCE)

    def _cut(self, path: Path, region: tuple, side: int):
        with self._reading:
            return face_picture(path, region, side)

    def keep(self, path: Path, faces) -> None:
        """The faces an analysis just found on a photo: cut now, in its thread, while
        the file is in memory, rather than read again from the disk when shown."""
        for face in faces or ():
            self.cache.face(path, face.region, FACE_SIDE, face_picture)

    def ahead(self, addresses) -> None:
        """The faces the person comes to next: cut meanwhile (main thread)."""
        reads = {}
        for address in addresses:
            n, region = address.removeprefix("image://face/").split("/")
            path, stamp = self.keys.paths[int(n)], self.keys.stamps.get(int(n))
            box = tuple(float(v) for v in region.split(","))
            reads[address] = lambda path=path, box=box, stamp=stamp: self.cache.face(
                path, box, FACE_SIDE, self._cut, stamp)
        self.maker.ahead(reads)

    def requestImage(self, id_, size, requested):
        later, id_ = id_.endswith("~"), id_.rstrip("~")
        try:
            n, region = id_.split("/")[:2]
            path = self.keys.paths[int(n)]
            region = tuple(float(v) for v in region.split(","))
        except (ValueError, IndexError):
            return QImage()
        side = max(requested.width(), requested.height()) if requested is not None else 0
        side = side if side > 0 else FACE_SIDE
        if self.cache is not None:
            stamp = self.keys.stamps.get(int(n))
            if later and self.maker is not None:
                kept = self.cache.face(path, region, side, None, stamp)
                if kept is None:
                    self.maker.ask(f"image://face/{id_}",
                                   lambda: self.cache.face(path, region, side, self._cut, stamp))
                    return _WAITING
            else:
                kept = self.cache.face(path, region, side, face_picture, stamp)
            image = QImage(str(kept)) if kept is not None else QImage()
        else:
            picture = face_picture(path, region, side)
            image = QImage() if picture is None else QImage(
                picture.tobytes(), picture.width, picture.height, 3 * picture.width,
                QImage.Format.Format_RGB888).copy()
        if image.isNull():  # Its photo cannot be read now (its disk away): an empty frame, not an error.
            image = _WAITING
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image
