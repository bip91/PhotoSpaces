"""What a photo's header says, read-only: capture date (EXIF) and size as
shown (orientation applied). One opening of the file, no decoding."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image

from .imaging import ORIENTATION, QUARTER_TURNS, ensure_heif_support

EXIF_IFD = 0x8769
TAG_DATETIME = 0x0132
TAG_DATETIME_ORIGINAL = 0x9003
TAG_DATETIME_DIGITIZED = 0x9004

_EXIF_FORMAT = "%Y:%m:%d %H:%M:%S"


def parse_exif_datetime(value: object) -> datetime | None:
    """Parse an EXIF date (``YYYY:MM:DD HH:MM:SS``); None when absent or invalid."""
    if isinstance(value, bytes):
        value = value.decode("ascii", errors="ignore")
    if not isinstance(value, str):
        return None
    text = value.strip().strip("\x00").strip()
    try:
        return datetime.strptime(text[:19], _EXIF_FORMAT)
    except ValueError:
        return None


@dataclass(frozen=True)
class Header:
    taken_at: datetime | None = None
    size: tuple[int, int] | None = None  # Width, height as shown; None if unreadable.


def read_header(path: Path) -> Header:
    """Capture date (DateTimeOriginal, then DateTimeDigitized, then DateTime)
    and size as shown, from the file's header; empty for an unreadable file."""
    ensure_heif_support()
    try:
        with Image.open(path) as image:
            width, height = image.size
            exif = image.getexif()
            sub = exif.get_ifd(EXIF_IFD)
    except Exception:  # Any unreadable file simply has nothing to say.
        return Header()
    size = (height, width) if exif.get(ORIENTATION) in QUARTER_TURNS else (width, height)
    for raw in (
        sub.get(TAG_DATETIME_ORIGINAL),
        sub.get(TAG_DATETIME_DIGITIZED),
        exif.get(TAG_DATETIME),
    ):
        parsed = parse_exif_datetime(raw)
        if parsed is not None:
            return Header(parsed, size)
    return Header(None, size)


def read_capture_date(path: Path) -> datetime | None:
    return read_header(path).taken_at
