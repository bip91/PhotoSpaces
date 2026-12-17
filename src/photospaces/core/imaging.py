"""Optional image format support."""

from __future__ import annotations

_heif_registered: bool | None = None


def ensure_heif_support() -> bool:
    """Register the HEIC/HEIF opener once, if pillow-heif is installed."""
    global _heif_registered
    if _heif_registered is None:
        try:
            from pillow_heif import register_heif_opener
        except ImportError:
            _heif_registered = False
        else:
            register_heif_opener()
            _heif_registered = True
    return _heif_registered


def load_preview(path, max_side: int):
    """The photo as an RGB Pillow image, upright, at most ``max_side`` wide or
    high; None if it can't be decoded. Reads the file, never writes it."""
    from PIL import Image, ImageOps

    from .elements import is_decodable

    if not is_decodable(path):
        return None
    ensure_heif_support()
    try:
        with Image.open(path) as image:
            image.draft("RGB", (max_side, max_side))  # Fast JPEG downscale.
            upright = ImageOps.exif_transpose(image)
            upright.thumbnail((max_side, max_side))
            return upright.convert("RGB")
    except Exception:
        return None


ORIENTATION = 0x0112
# EXIF orientations that turn the picture a quarter: width and height swap.
QUARTER_TURNS = (5, 6, 7, 8)


def upright_size(image) -> tuple[int, int]:
    """Full size of an opened Pillow image, as shown (EXIF orientation applied).
    Call before ``draft``, which shrinks the decoded size."""
    width, height = image.size
    try:
        orientation = image.getexif().get(ORIENTATION)
    except Exception:
        orientation = None
    return (height, width) if orientation in QUARTER_TURNS else (width, height)
