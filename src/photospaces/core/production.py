"""What becomes of a photo when it goes out (docs/08): a ``Production`` makes it,
and says of what nature is what it gives (``gives``). It may use more to make it (the
recipe, later the faces to frame them): what counts at the frontier is what comes out.

No Qt, no library: made in a worker thread, from a ``Piece`` read before on the main one.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

from .edits import Recipe, render

PICTURE = "picture"  # A photo as one sees it: its pixels, nothing it says of itself.
FILE_NAME = "file name"  # What its file is called: it may say who, or where.


class Unreadable(Exception):
    """This photo gives nothing: its file cannot be read."""


class Leak(Exception):
    """What was made says more than its production announces: it must not go out."""


class Piece(NamedTuple):
    path: Path
    recipe: Recipe


class Production:
    gives: frozenset[str] = frozenset()  # The natures of data in what it makes.
    extension = ""

    def make(self, piece: Piece) -> bytes:
        raise NotImplementedError

    def check(self, made: bytes) -> None:
        """Read again what was made; raises ``Leak`` if there is more in it than ``gives``."""
        raise NotImplementedError


class FlatPicture(Production):
    """A JPEG of the photo as shown, edits applied, in the colours every screen expects (sRGB)."""

    gives = frozenset({PICTURE})
    extension = ".jpg"
    QUALITY = 88
    # What Pillow reads of a bare JPEG: how to decode it, nothing on the photo.
    BARE = frozenset({"jfif", "jfif_version", "jfif_unit", "jfif_density", "progressive", "progression"})

    def __init__(self, side: int = 0) -> None:
        self.side = side or 100_000  # Its longest one, at most: never enlarged; 0: whole.

    def make(self, piece: Piece) -> bytes:
        drawn = render(piece.path, self.side, piece.recipe)
        if drawn is None:
            raise Unreadable(piece.path.name)
        picture = _in_srgb(drawn[0], _profile(piece.path))
        picture.info = {}  # Pillow writes back the comment of the file it was read from.
        made = io.BytesIO()
        picture.save(made, "JPEG", quality=self.QUALITY)
        return made.getvalue()

    def check(self, made: bytes) -> None:
        from PIL import Image
        with Image.open(io.BytesIO(made)) as image:
            more = set(image.info) - self.BARE
            if image.format != "JPEG" or more or image.getexif():
                raise Leak(", ".join(sorted(more)) or "exif")


def _profile(path: Path) -> bytes | None:
    """The colours the file is written in, if it says so (a phone's are wider than sRGB)."""
    from .imaging import opened
    try:
        with opened(path) as image:
            return image.info.get("icc_profile")
    except Exception:
        return None


def _in_srgb(picture, profile: bytes | None):
    if not profile:
        return picture
    from PIL import ImageCms
    try:
        return ImageCms.profileToProfile(picture, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                                         ImageCms.createProfile("sRGB"))
    except (ImageCms.PyCMSError, OSError):  # Not a profile of colours (greys, printing inks): as it is.
        return picture


def file_names(pieces: Sequence[Piece], extension: str, named: bool) -> list[str]:
    """What to call what was made of each, no two alike: as its file (``named``), else a mere number."""
    if not named:
        width = max(2, len(str(len(pieces))))
        return [f"Photo{extension}"] if len(pieces) == 1 else \
            [f"Photo {k:0{width}}{extension}" for k in range(1, len(pieces) + 1)]
    found: list[str] = []
    taken: set[str] = set()
    for piece in pieces:
        stem, n = piece.path.stem, 1
        while (name := f"{stem}{f' ({n})' if n > 1 else ''}{extension}").casefold() in taken:
            n += 1
        taken.add(name.casefold())
        found.append(name)
    return found


__all__ = ["FILE_NAME", "PICTURE", "file_names", "FlatPicture", "Leak", "Piece", "Production", "Unreadable"]
