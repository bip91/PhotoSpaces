"""Typed elements: the base object of the library.

The object model does not assume a photo: an element is any file, typed as
photo, video or other. Non-image files are never hidden.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path


class Kind(StrEnum):
    PHOTO = "photo"
    VIDEO = "video"
    OTHER = "other"


RAW_EXTENSIONS = frozenset(
    {".arw", ".cr2", ".cr3", ".dng", ".nef", ".orf", ".raf", ".rw2", ".srw", ".pef"}
)
# Formats Pillow (with pillow-heif) can decode for thumbnails.
DECODABLE_EXTENSIONS = frozenset(
    {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".heif"}
)
PHOTO_EXTENSIONS = DECODABLE_EXTENSIONS | RAW_EXTENSIONS
VIDEO_EXTENSIONS = frozenset(
    {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".mts", ".m2ts", ".3gp", ".wmv", ".webm"}
)


def kind_for(path: Path) -> Kind:
    suffix = path.suffix.lower()
    if suffix in PHOTO_EXTENSIONS:
        return Kind.PHOTO
    if suffix in VIDEO_EXTENSIONS:
        return Kind.VIDEO
    return Kind.OTHER


def is_decodable(path: Path) -> bool:
    return path.suffix.lower() in DECODABLE_EXTENSIONS


@dataclass(frozen=True, slots=True)
class Element:
    """A file of the library.

    ``path`` is where the file currently is; ``name`` is what the user sees
    (it differs from ``path.name`` for a file stored in the trash). ``id`` is
    the element's identity in the universe (engine), None until registered.
    """

    path: Path
    root: Path
    name: str
    kind: Kind
    size: int
    mtime: float
    added: float
    taken_at: datetime | None = None
    id: str | None = None

    @property
    def date(self) -> datetime:
        """Capture date when known, modification date otherwise."""
        return self.taken_at or datetime.fromtimestamp(self.mtime)

    @property
    def folder(self) -> Path:
        return self.path.parent


def make_element(
    path: Path,
    root: Path,
    *,
    stat: os.stat_result | None = None,
    name: str | None = None,
    read_date: bool = True,
) -> Element:
    """Build an element from a file on disk. Reads only, never writes."""
    from .exif import read_capture_date

    st = stat or path.stat()
    display_name = name or path.name
    kind = kind_for(Path(display_name))
    taken_at = read_capture_date(path) if read_date and kind is Kind.PHOTO else None
    return Element(
        path=path,
        root=root,
        name=display_name,
        kind=kind,
        size=st.st_size,
        mtime=st.st_mtime,
        # Copy time: creation time on Windows, metadata change time on Linux.
        added=max(st.st_mtime, st.st_ctime),
        taken_at=taken_at,
    )
