"""What a file says about itself: size, dimensions, camera, place. Read-only.

Raw values only; the interface words and formats them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .exif import EXIF_IFD, TAG_DATETIME, TAG_DATETIME_DIGITIZED, TAG_DATETIME_ORIGINAL, parse_exif_datetime
from .imaging import ensure_heif_support, upright_size

GPS_IFD = 0x8825
MAKE, MODEL, SOFTWARE = 0x010F, 0x0110, 0x0131
EXPOSURE_TIME, F_NUMBER, ISO, FLASH, FOCAL_LENGTH, LENS_MODEL = (
    0x829A, 0x829D, 0x8827, 0x9209, 0x920A, 0xA434)
GPS_LAT_REF, GPS_LAT, GPS_LON_REF, GPS_LON, GPS_ALT_REF, GPS_ALT = 1, 2, 3, 4, 5, 6


@dataclass(frozen=True)
class FileInfo:
    path: Path
    size_bytes: int
    modified: datetime
    format: str | None = None  # « JPEG », « HEIF »…; None if not an image.
    width: int | None = None
    height: int | None = None
    taken: datetime | None = None
    camera: str | None = None
    lens: str | None = None
    f_number: float | None = None
    exposure: float | None = None  # Seconds.
    iso: int | None = None
    focal_length: float | None = None  # Millimetres.
    flash: bool | None = None
    software: str | None = None
    latitude: float | None = None  # Degrees, north positive.
    longitude: float | None = None  # Degrees, east positive.
    altitude: float | None = None  # Metres.


def _text(value) -> str | None:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="ignore")
    if not isinstance(value, str):
        return None
    value = value.strip().strip("\x00").strip()
    return value or None


def _number(value) -> float | None:
    if isinstance(value, tuple):  # Some cameras write a list.
        value = value[0] if value else None
    try:
        number = float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return number if number == number else None  # NaN: 0/0 rationals.


def _degrees(value, ref) -> float | None:
    try:
        d, m, s = (float(x) for x in value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    degrees = d + m / 60 + s / 3600
    return -degrees if _text(ref) in ("S", "W") else degrees


def _camera(make: str | None, model: str | None) -> str | None:
    if make and model and model.casefold().startswith(make.casefold().split()[0]):
        return model  # « Canon Canon EOS 80D » reads « Canon EOS 80D ».
    return " ".join(p for p in (make, model) if p) or None


def read_info(path: Path) -> FileInfo:
    """Never raises for an unreadable image: it then has file facts only."""
    path = Path(path)
    st = path.stat()
    base = dict(path=path, size_bytes=st.st_size, modified=datetime.fromtimestamp(st.st_mtime))
    ensure_heif_support()
    try:
        from PIL import Image

        with Image.open(path) as image:
            width, height = upright_size(image)
            image_format = image.format
            exif = image.getexif()
            sub = exif.get_ifd(EXIF_IFD)
            gps = exif.get_ifd(GPS_IFD)
    except Exception:
        return FileInfo(**base)

    taken = None
    for raw in (sub.get(TAG_DATETIME_ORIGINAL), sub.get(TAG_DATETIME_DIGITIZED), exif.get(TAG_DATETIME)):
        taken = parse_exif_datetime(raw)
        if taken is not None:
            break
    flash = sub.get(FLASH)
    iso = _number(sub.get(ISO))
    latitude = longitude = altitude = None
    if GPS_LAT in gps and GPS_LON in gps:
        latitude = _degrees(gps[GPS_LAT], gps.get(GPS_LAT_REF))
        longitude = _degrees(gps[GPS_LON], gps.get(GPS_LON_REF))
        altitude = _number(gps.get(GPS_ALT))
        if altitude is not None and gps.get(GPS_ALT_REF) in (1, b"\x01"):
            altitude = -altitude
    return FileInfo(
        **base, format=image_format, width=width, height=height, taken=taken,
        camera=_camera(_text(exif.get(MAKE)), _text(exif.get(MODEL))),
        lens=_text(sub.get(LENS_MODEL)),
        f_number=_number(sub.get(F_NUMBER)),
        exposure=_number(sub.get(EXPOSURE_TIME)),
        iso=int(iso) if iso is not None else None,
        focal_length=_number(sub.get(FOCAL_LENGTH)),
        flash=bool(int(flash) & 1) if isinstance(flash, int) else None,
        software=_text(exif.get(SOFTWARE)),
        latitude=latitude, longitude=longitude, altitude=altitude,
    )
