"""Thumbnail disk cache. Writes only in the user's cache folder.

Key = file path + file size + modification time (+ thumbnail size).
No Qt here: the UI calls ``get`` from its worker threads.
"""

from __future__ import annotations

import hashlib
import io
import os
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageOps

from .elements import has_picture
from .imaging import opened

DEFAULT_SIZE = 256


def default_cache_dir() -> Path:
    """The universe's cache (core/universes: « photospaces-tempo » for another one)."""
    if override := os.environ.get("PHOTOSPACES_CACHE_DIR"):
        return Path(override)
    from .universes import suffix
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return base / f"PhotoSpaces{suffix()}" / "cache"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / f"PhotoSpaces{suffix()}"
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / f"photospaces{suffix()}"


@dataclass(frozen=True)
class Stamp:
    """What the index knows of a file, for a thumbnail when the file can't be
    read (its disk unplugged, or not brought from a server): the cache key, and its upright size."""

    size: int
    mtime: float
    width: int | None = None
    height: int | None = None
    # side → a small picture of a file not brought here (core/access.Access.picture).
    picture: Callable[[int], bytes | None] | None = field(default=None, compare=False)


class ThumbnailCache:
    def __init__(self, cache_dir: Path | None = None, size: int = DEFAULT_SIZE) -> None:
        self.folder = Path(cache_dir or default_cache_dir()) / "thumbnails"
        self.size = size

    def _key(self, path: Path, size: int, mtime: float) -> str:
        # The modification time as the index keeps it (st_mtime, a float): the
        # same key with the file there or its disk unplugged (``Stamp``).
        text = f"{Path(path).resolve()}|{size}|{mtime!r}|{self.size}"
        return hashlib.sha1(text.encode("utf-8")).hexdigest()

    @staticmethod
    def _file(path: Path, stamp: Stamp | None) -> tuple[int, float]:
        """Its size and time: the file's, else what the index knows (unplugged)."""
        try:
            st = Path(path).stat()
            return st.st_size, st.st_mtime
        except OSError:
            if stamp is None:
                raise
            return stamp.size, stamp.mtime

    def cached_path(self, path: Path, stamp: Stamp | None = None) -> Path:
        key = self._key(path, *self._file(path, stamp))
        return self.folder / key[:2] / f"{key}.jpg"

    def face(self, path: Path, region: tuple, side: int, cut, stamp: Stamp | None = None) -> Path | None:
        """A face's square picture, ``side`` pixels, made once by ``cut(path,
        region, side)`` (a Pillow image, None if the photo can't be read) and
        kept beside the thumbnails, by the file as they are: cutting it reads
        the photo again (~180 ms, measured 2026-12-20), reading it back ~1 ms.
        ``cut`` None: only if already made."""
        try:
            size, mtime = self._file(path, stamp)
        except OSError:
            return None
        text = f"{self._key(path, size, mtime)}|face|{','.join(f'{v:.4f}' for v in region)}|{side}"
        key = hashlib.sha1(text.encode("utf-8")).hexdigest()
        target = self.folder.parent / "faces" / key[:2] / f"{key}.jpg"
        if target.exists():
            return target
        picture = cut(path, region, side) if cut is not None else None
        if picture is None:
            return None
        return self._put(target, picture, quality=88)

    @staticmethod
    def _put(target: Path, picture, quality: int = 85) -> Path:
        """Whole or not at all: another thread may be reading it."""
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f"{target.stem}.{uuid.uuid4().hex}.tmp")
        picture.convert("RGB").save(temporary, "JPEG", quality=quality)
        os.replace(temporary, target)
        return target

    def kept(self, path: Path, recipe=None, stamp: Stamp | None = None) -> Path | None:
        """The thumbnail if it is already made (as ``get`` would give it),
        else None: nothing is read but the file's size and time (~0.1 ms)."""
        path = Path(path)
        try:
            target = self.cached_path(path, stamp)
        except OSError:
            return None
        if recipe is not None:
            recipe = recipe.without("resize")
            if recipe.digest:
                target = target.with_name(f"{target.stem}-{recipe.digest}.jpg")
        return target if target.exists() else None

    def get(self, path: Path, recipe=None, stamp: Stamp | None = None) -> Path | None:
        """Path of the thumbnail, made if needed; None if the file can't be
        decoded. With a recipe (core/edits): the photo as edited, made once
        from the plain thumbnail and kept under its recipe's digest. With a
        ``stamp``: the one kept, if the file can't be read (unplugged)."""
        path = Path(path)
        if recipe is not None:
            recipe = recipe.without("resize")  # A size is for the output, not the tile.
            if recipe.digest:
                return self._edited(path, recipe, stamp)
        if not has_picture(path):
            return None
        try:
            target = self.cached_path(path, stamp)
        except OSError:
            return None
        if target.exists():
            return target
        try:
            given = stamp.picture(self.size) if stamp is not None and stamp.picture is not None else None
            with opened(path) if given is None else Image.open(io.BytesIO(given)) as image:
                image.draft("RGB", (self.size, self.size))  # Fast JPEG downscale.
                thumb = ImageOps.exif_transpose(image)
                thumb.thumbnail((self.size, self.size))
                thumb = thumb.convert("RGB")
        except Exception:
            return None
        return self._put(target, thumb)

    def _edited(self, path: Path, recipe, stamp: Stamp | None = None) -> Path | None:
        plain = self.get(path, stamp=stamp)
        if plain is None:
            return None
        target = plain.with_name(f"{plain.stem}-{recipe.digest}.jpg")
        if target.exists():
            return target
        from .imaging import upright_size
        try:
            if stamp is not None and stamp.width and not path.exists():
                size = (stamp.width, stamp.height)
            else:
                with opened(path) as original:
                    size = upright_size(original)  # The recipe is in the original's pixels.
            with Image.open(plain) as image:
                edited, _ = recipe.apply(image.convert("RGB"), size)
            edited.thumbnail((self.size, self.size))
        except Exception:
            return None
        return self._put(target, edited)
