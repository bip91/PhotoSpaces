"""Typed elements: the base object of the library.

The object model does not assume a photo: an element is any file, typed as
photo, video or other. Non-image files are never hidden.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from .folding import fold


class Kind(StrEnum):
    PHOTO = "photo"
    VIDEO = "video"
    OTHER = "other"


UNSHOWN = (0, 0)  # The size of a video no picture was found of: read, not to read again at each start.
SHOT = frozenset((Kind.PHOTO, Kind.VIDEO))  # What a camera takes: what places and events are about.


RAW_EXTENSIONS = frozenset(
    {".arw", ".cr2", ".cr3", ".dng", ".nef", ".orf", ".raf", ".rw2", ".srw", ".pef"}
)
# What shows a picture (core/imaging.opened): the formats of Pillow (with pillow-heif), and raw files.
PILLOW_EXTENSIONS = frozenset(
    {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".heif"}
)
DECODABLE_EXTENSIONS = PILLOW_EXTENSIONS | RAW_EXTENSIONS
PHOTO_EXTENSIONS = DECODABLE_EXTENSIONS
# The picture a camera or a phone writes beside its raw file, same name (IMG_1.CR2, IMG_1.JPG).
TWIN_EXTENSIONS = frozenset({".jpg", ".jpeg", ".heic", ".heif"})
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


def has_picture(path: Path) -> bool:
    """Something stands for it in a tile: a photo itself, a moment of a video."""
    suffix = path.suffix.lower()
    return suffix in DECODABLE_EXTENSIONS or suffix in VIDEO_EXTENSIONS


@dataclass(frozen=True, slots=True)
class Element:
    """A file of the library.

    ``path`` is where the file currently is; ``name`` is what the user sees
    (it differs from ``path.name`` for a file stored in the trash). ``id`` is
    the element's identity in the universe (engine), None until registered.

    The last fields are worked out once, when the element is made (``replace``
    makes them again): a search over 50 000 elements reads them instead of
    recomputing them for each element (tools/bench_search.py).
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
    # Size as shown (orientation applied), read from the header with the
    # date; None until read, or without an image (docs/05, « Affichages et
    # aperçus »: a display needs the proportions before the image).
    width: int | None = None
    height: int | None = None
    camera: str | None = None  # Make and model, from the header (core/cameras).
    derived_from: str | None = None  # A version: its original's name, as the file says (core/versions).
    # Worked out from the fields above.
    date: datetime = field(init=False, repr=False, compare=False)  # Capture date, else modification.
    day: int = field(init=False, repr=False, compare=False)  # ``date``'s ordinal day.
    sort_key: tuple[float, str] = field(init=False, repr=False, compare=False)  # By date, then name.
    folded_name: str = field(init=False, repr=False, compare=False)  # ``fold(name)``.
    extension: str = field(init=False, repr=False, compare=False)  # Of ``name``, lower case, with its dot.
    folder_text: str = field(init=False, repr=False, compare=False)  # ``str(folder)``.
    # Its tile's width / height, worked out when first asked by a display
    # (presentation/displays.tile_proportions: the decoders live there).
    tile_proportions: float | None = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        moment = self.taken_at or datetime.fromtimestamp(self.mtime)
        day = moment.toordinal()
        seconds = day * 86400 + moment.hour * 3600 + moment.minute * 60 + moment.second \
            + moment.microsecond / 1e6
        _set = object.__setattr__
        _set(self, "date", moment)
        _set(self, "day", day)
        _set(self, "sort_key", (seconds, self.name))
        _set(self, "folded_name", fold(self.name))
        _set(self, "extension", os.path.splitext(self.name)[1].lower())
        _set(self, "folder_text", os.path.dirname(str(self.path)))
        _set(self, "tile_proportions", None)

    @property
    def folder(self) -> Path:
        return self.path.parent

    # A member of a view (docs/05, A16): what the checks hold and the grid
    # shows. A photo is its own; a face (core/naming.FaceMember) is a part of one.
    @property
    def key(self) -> Path:
        return self.path

    @property
    def element(self) -> Element:
        return self

    kind_word = ("photo", "photos")
    is_element = True  # The library's element itself (a face, a camera's card: made from photos).
    region = None  # The part of its photo it shows (None: all of it; a face: its box).
    caption = ""  # What its tile says under its name.


def make_element(
    path: Path,
    root: Path,
    *,
    stat: os.stat_result | None = None,
    name: str | None = None,
    read_date: bool = True,
    header=None,
) -> Element:
    """Build an element from a file on disk. Reads only, never writes. ``header``: what is
    already known of it (core/exif.Header), not read then."""
    from .exif import Header, read_header

    st = stat or path.stat()
    display_name = name or path.name
    kind = kind_for(Path(display_name))
    if header is None:
        header = read_header(path) if read_date and kind in SHOT else Header()
    unread = UNSHOWN if kind is Kind.VIDEO and read_date else (None, None)
    width, height = header.size or unread
    return Element(
        path=path,
        root=root,
        name=display_name,
        kind=kind,
        size=st.st_size,
        mtime=st.st_mtime,
        # Copy time: creation time on Windows, metadata change time on Linux.
        added=max(st.st_mtime, st.st_ctime),
        taken_at=header.taken_at,
        width=width,
        height=height,
        camera=header.camera,
        derived_from=header.derived_from,
    )
