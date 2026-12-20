"""Images for the QML page: thumbnails, photos shown large, the bar's icons."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtQuick import QQuickImageProvider

from photospaces.core import ThumbnailCache
from photospaces.ui import icons, style


class ThumbKeys:
    """A number per file, for the thumbnails' addresses (image://thumb/<n>):
    the same photo keeps its number from view to view, so Qt's cache serves it."""

    def __init__(self) -> None:
        self._keys: dict[Path, int] = {}
        self.paths: list[Path] = []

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
            path = self.keys.paths[int(id_.split("/")[0])]
        except (ValueError, IndexError):
            return QImage()
        if self.synthetic:
            image = QImage(240, 180, QImage.Format.Format_RGB32)
            digest = hashlib.md5(str(path).encode()).digest()
            image.fill(QColor.fromHsv(digest[0] * 360 // 256, 40 + digest[1] % 50,
                                      150 + digest[2] % 70))
            time.sleep(0.002)  # About what reading a cached thumbnail costs.
        else:
            thumb = self.cache.get(path)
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
        self._recipes: dict[int, object] = {}

    def address(self, path: Path, recipe) -> str:
        n = self.keys(path)
        self._recipes[n] = recipe
        return f"image://large/{n}/{hash(recipe) & 0xFFFFFF:x}"

    def requestImage(self, id_, size, requested):
        from photospaces.core.edits import Recipe, render
        try:
            n = int(id_.split("/")[0])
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
            rendered = render(path, side, self._recipes.get(n, Recipe()))
            if rendered is None:
                image = QImage()
            else:
                picture, _ = rendered
                image = QImage(picture.tobytes(), picture.width, picture.height, 3 * picture.width,
                               QImage.Format.Format_RGB888).copy()
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image


class Icons(QQuickImageProvider):
    """Icons drawn by ui/icons: « image://icon/trash/#8E3A17 »."""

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


def face_picture(path: Path, region: tuple[float, float, float, float], side: int):
    """A square around a face (``region`` in parts of the upright photo),
    ``side`` pixels: a Pillow image, or None if the photo cannot be read.
    The photo is read only as large as the face needs (``draft``)."""
    from PIL import Image, ImageOps

    from photospaces.core.imaging import ensure_heif_support
    x, y, w, h = region
    ensure_heif_support()
    try:
        with Image.open(path) as image:
            need = side / max(min(w, h) * FACE_MARGIN, 0.01)
            image.draft("RGB", (int(need), int(need)))
            upright = ImageOps.exif_transpose(image).convert("RGB")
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
    nothing is read from the cache of faces in Qt's loading threads)."""

    def __init__(self, keys: ThumbKeys) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image,
                         QQuickImageProvider.Flag.ForceAsynchronousImageLoading)
        self.keys = keys

    def requestImage(self, id_, size, requested):
        try:
            n, region = id_.split("/")[:2]
            path = self.keys.paths[int(n)]
            region = tuple(float(v) for v in region.split(","))
        except (ValueError, IndexError):
            return QImage()
        side = max(requested.width(), requested.height()) if requested is not None else 0
        picture = face_picture(path, region, side if side > 0 else FACE_SIDE)
        if picture is None:
            image = QImage()
        else:
            image = QImage(picture.tobytes(), picture.width, picture.height, 3 * picture.width,
                           QImage.Format.Format_RGB888).copy()
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image
