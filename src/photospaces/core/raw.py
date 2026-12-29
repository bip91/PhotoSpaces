"""Raw files (NEF, CR2, CR3, ARW, DNG…; ProRAW of an iPhone), by LibRaw.

A raw file holds the picture the camera made of it: a JPEG, most often full
size, taken out in milliseconds (measured 2026-12-29: 3 ms, against 0.3 to
1.4 s to develop the raw data). It is what the person saw on the camera, and
all we show: developing is other programs' trade (docs/01). Without one, or
with a tiny one, the data are developed at half size.

``opened`` gives a Pillow picture as ``Image.open`` would, with the raw
file's own EXIF: whoever reads photos reads these alike
(``core/imaging.opened``). Read only.
"""

from __future__ import annotations

import io
from pathlib import Path

from .imaging import ORIENTATION

SMALL = 1024  # Longest side: a smaller picture inside is only good for the camera's screen.
EXIF_IFD, GPS_IFD, MAKER_NOTE = 0x8769, 0x8825, 0x927C
# What is kept of the first directory: the rest describes how the raw file is laid out.
KEPT = (0x010E, 0x010F, 0x0110, 0x0131, 0x0132, 0x013B, 0x8298)  # Description, make, model, software, date, author, rights.
TURNS = {3: 3, 5: 8, 6: 6}  # LibRaw's « flip » → EXIF's orientation.


def misread(width: int | None, height: int | None) -> bool:
    """A size read before 2026-12-29: the one of the thumbnail inside (160 × 120)."""
    return bool(width and height) and max(width, height) < SMALL


def opened(path: Path):
    """The picture inside, to be closed; raises if there is none to read."""
    import rawpy
    from PIL import Image

    image, orientation = None, 1
    with rawpy.imread(str(path)) as raw:
        try:
            inside = raw.extract_thumb()
            if inside.format == rawpy.ThumbFormat.JPEG:
                image = Image.open(io.BytesIO(inside.data))
                orientation = TURNS.get(raw.sizes.flip, 1)
        except (rawpy.LibRawError, OSError):
            pass
        if image is None or max(image.size) < SMALL:
            image = Image.fromarray(raw.postprocess(use_camera_wb=True, half_size=True))  # Upright.
            orientation = 1
    said = _exif(path, image, orientation)
    image.info["exif"] = said
    image.getexif().load(said)  # Pillow may have read the picture's own already.
    image.format = f"RAW ({path.suffix[1:].upper()})"
    return image


def _exif(path: Path, inside, orientation: int) -> bytes:
    """What the raw file says of the shot (most are TIFF files Pillow reads
    the directories of), else what the picture inside says."""
    from PIL import Image
    said = Image.Exif()
    try:
        with Image.open(path) as file:
            _copy(file.getexif(), said)
        data = _bytes(said, orientation)
        if data:
            return data
    except Exception:  # Not a TIFF (CR3, RAF…).
        pass
    said = Image.Exif()
    _copy(inside.getexif(), said)
    return _bytes(said, orientation) or _bytes(Image.Exif(), orientation)


def _copy(source, target) -> None:
    for tag in KEPT:
        if tag in source:
            target[tag] = source[tag]
    for directory in (EXIF_IFD, GPS_IFD):
        values = {k: v for k, v in source.get_ifd(directory).items() if k != MAKER_NOTE}
        if values:
            target.get_ifd(directory).update(values)


def _bytes(exif, orientation: int) -> bytes:
    exif[ORIENTATION] = orientation
    try:
        return exif.tobytes()
    except Exception:  # A value the camera wrote askew.
        return b""
