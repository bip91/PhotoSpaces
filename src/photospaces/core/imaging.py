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
