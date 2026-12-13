"""Capture date from EXIF, read-only."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PIL import Image

from .imaging import ensure_heif_support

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


def read_capture_date(path: Path) -> datetime | None:
    """DateTimeOriginal, then DateTimeDigitized, then DateTime; None otherwise."""
    ensure_heif_support()
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            sub = exif.get_ifd(EXIF_IFD)
    except Exception:  # Any unreadable file simply has no EXIF date.
        return None
    for raw in (
        sub.get(TAG_DATETIME_ORIGINAL),
        sub.get(TAG_DATETIME_DIGITIZED),
        exif.get(TAG_DATETIME),
    ):
        parsed = parse_exif_datetime(raw)
        if parsed is not None:
            return parsed
    return None
