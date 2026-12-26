"""Images for the QML page: thumbnails, photos shown large, the bar's icons."""

from __future__ import annotations

import hashlib
import threading
import time
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtQuick import QQuickImageProvider

from photospaces.core import ThumbnailCache
from photospaces.quick import icons, style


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

    def address(self, path: Path) -> str:
        """« image://thumb/<n> », or « …/<n>/<digest> » for a photo edited:
        its thumbnail as edited, a new address when the recipe changes."""
        n = self(path)
        stamp = self.stamp_of(path) if self.stamp_of is not None else None
        if stamp is not None:
            self.stamps[n] = stamp
        else:
            self.stamps.pop(n, None)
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


class Thumbnails(QQuickImageProvider):
    """Asked by the grid's Image items with asynchronous: true: Qt then calls
    this from its own loading threads, never from the main one."""

    def __init__(self, keys: ThumbKeys, cache: ThumbnailCache, synthetic: bool = False) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image,
                         QQuickImageProvider.Flag.ForceAsynchronousImageLoading)
        self.keys = keys
        self.cache = cache
        self.synthetic = synthetic  # Photos that do not exist: a colour each.

    def requestImage(self, id_, size, requested):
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
            time.sleep(0.002)  # About what reading a cached thumbnail costs.
        else:
            recipe = self.keys.recipes.get((n, digest)) if digest else None
            thumb = self.cache.get(path, recipe, self.keys.stamps.get(n))
            image = QImage(str(thumb)) if thumb else QImage()
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image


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

    def address(self, path: Path, recipe) -> str:
        """By the file and its recipe: one photo can show with several (the
        retouching's effects side by side, before and after)."""
        n, v = self.keys(path), f"{hash(recipe) & 0xFFFFFF:x}"
        stamp = self.keys.stamp_of(path) if self.keys.stamp_of is not None else None
        if stamp is not None:
            v += "-t"  # Shown from its thumbnail: another address once its disk is back.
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
        side = 56
        pixmap = QPixmap(side, side)
        pixmap.fill(Qt.GlobalColor.transparent)
        draw = getattr(icons, name, None)
        if draw is not None:
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            draw(painter, QRectF(2, 2, side - 4, side - 4), QColor(colour or style.TEXT))
            painter.end()
        if size is not None:
            size.setWidth(side)
            size.setHeight(side)
        return pixmap


FACE_SIDE = 160  # A face's picture, when its frame does not say.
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
    from PIL import Image, ImageOps

    from photospaces.core.imaging import ensure_heif_support
    with _read_lock:
        lock = _path_locks.setdefault(path, threading.Lock())
    with lock:  # A second face of the same photo waits for the first reading.
        with _read_lock:
            kept = _read.get(path)
            if kept is not None and (min(kept.size) >= need or kept.info.get("whole")):
                _read.move_to_end(path)
                return kept
        ensure_heif_support()
        with Image.open(path) as image:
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
    on disk once cut, with a cache (core/thumbnails.ThumbnailCache.face)."""

    def __init__(self, keys: ThumbKeys, cache: ThumbnailCache | None = None) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image,
                         QQuickImageProvider.Flag.ForceAsynchronousImageLoading)
        self.keys = keys
        self.cache = cache

    def requestImage(self, id_, size, requested):
        try:
            n, region = id_.split("/")[:2]
            path = self.keys.paths[int(n)]
            region = tuple(float(v) for v in region.split(","))
        except (ValueError, IndexError):
            return QImage()
        side = max(requested.width(), requested.height()) if requested is not None else 0
        side = side if side > 0 else FACE_SIDE
        if self.cache is not None:
            kept = self.cache.face(path, region, side, face_picture, self.keys.stamps.get(int(n)))
            image = QImage(str(kept)) if kept is not None else QImage()
        else:
            picture = face_picture(path, region, side)
            image = QImage() if picture is None else QImage(
                picture.tobytes(), picture.width, picture.height, 3 * picture.width,
                QImage.Format.Format_RGB888).copy()
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image
