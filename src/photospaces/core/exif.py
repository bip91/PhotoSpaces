"""What a photo's header says, read-only: capture date (EXIF), size as
shown (orientation applied) and camera. One opening of the file, no decoding."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from . import film
from .elements import VIDEO_EXTENSIONS
from .imaging import ORIENTATION, QUARTER_TURNS, opened

EXIF_IFD = 0x8769
TAG_DATETIME = 0x0132
TAG_DATETIME_ORIGINAL = 0x9003
TAG_DATETIME_DIGITIZED = 0x9004
MAKE, MODEL = 0x010F, 0x0110

_EXIF_FORMAT = "%Y:%m:%d %H:%M:%S"


def text_of(value) -> str | None:
    """An EXIF text, cleaned (None if empty or not text)."""
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="ignore")
    if not isinstance(value, str):
        return None
    value = value.strip().strip("\x00").strip()
    return value or None


def camera_name(make: str | None, model: str | None) -> str | None:
    """The camera, as the person knows it: « NIKON Z 5 »."""
    if make and model and model.casefold().startswith(make.casefold().split()[0]):
        return model  # « Canon Canon EOS 80D » reads « Canon EOS 80D ».
    return " ".join(p for p in (make, model) if p) or None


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
    camera: str | None = None  # Make and model (core/cameras): what the outings are cut by.
    # The original this picture is a version of, as the file says it (core/versions).
    derived_from: str | None = None


_DERIVED = (re.compile(rb'DerivedFrom="([^"]+)"'), re.compile(rb"<xmpMM:DerivedFrom>([^<]+)</xmpMM:DerivedFrom>"))
_LIGHTZONE = re.compile(rb'<Image [^>]*relativePath="([^"]+)"')


def derived_from(image) -> str | None:
    """The original's name an opened picture says it comes from: LightZone's
    « _lzn » keep it in their own segment (``relativePath``), ours and other
    programs' in the standard XMP field (``xmpMM:DerivedFrom``)."""
    try:
        for marker, data in getattr(image, "applist", ()):
            if marker == "APP4" and data.startswith(b"<LightZoneTransform"):
                found = _LIGHTZONE.search(data)
                if found:
                    return _text(found.group(1))
        xmp = image.info.get("xmp")
        if isinstance(xmp, str):
            xmp = xmp.encode("utf-8")
        for pattern in _DERIVED if xmp else ():
            found = pattern.search(xmp)
            if found:
                return _text(found.group(1))
    except Exception:
        return None
    return None


def _text(raw: bytes) -> str | None:
    from html import unescape
    text = unescape(raw.decode("utf-8", "replace")).strip()
    return text or None


def read_header(path: Path) -> Header:
    """What the file says (``_picture_header``); a film whose camera wrote no picture beside it
    says itself when it was shot (core/film)."""
    header = _picture_header(path)
    if path.suffix.lower() not in VIDEO_EXTENSIONS or (header.taken_at and header.camera):
        return header
    taken, maker, model = film.said(path)
    return replace(header, taken_at=header.taken_at or taken, camera=header.camera or camera_name(maker, model))


def _picture_header(path: Path) -> Header:
    """Capture date (DateTimeOriginal, then DateTimeDigitized, then DateTime)
    and size as shown, from the file's header; empty for an unreadable file."""
    try:
        with opened(path) as image:
            width, height = image.size
            exif = image.getexif()
            sub = exif.get_ifd(EXIF_IFD)
            derived = derived_from(image)
    except Exception:  # Any unreadable file simply has nothing to say.
        return Header()
    size = (height, width) if exif.get(ORIENTATION) in QUARTER_TURNS else (width, height)
    camera = camera_name(text_of(exif.get(MAKE)), text_of(exif.get(MODEL)))
    for raw in (
        sub.get(TAG_DATETIME_ORIGINAL),
        sub.get(TAG_DATETIME_DIGITIZED),
        exif.get(TAG_DATETIME),
    ):
        parsed = parse_exif_datetime(raw)
        if parsed is not None:
            return Header(parsed, size, camera, derived)
    return Header(None, size, camera, derived)


def read_capture_date(path: Path) -> datetime | None:
    return read_header(path).taken_at
