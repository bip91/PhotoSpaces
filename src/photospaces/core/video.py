"""The picture that stands for a video: one of its first moments, upright,
read by OpenCV (it comes with the recognition, « faces » in pyproject); else
the small picture its camera wrote beside it (MAH00046.THM beside
MAH00046.MP4), which also says the day and the camera. Read only.
"""

from __future__ import annotations

from pathlib import Path

MOMENT_MS = 1000  # The very first picture is often black, or blurred.


def beside(path: Path) -> Path | None:
    """The .THM its camera wrote with it."""
    for extension in (".THM", ".thm"):
        found = path.with_suffix(extension)
        if found.exists():
            return found
    return None


def opened(path: Path):
    """A Pillow picture of the video, to be closed; raises if there is none."""
    from PIL import Image
    small = beside(path)
    frame = _frame(path)
    if frame is None:
        if small is None:
            raise OSError(f"{path.name}: no picture")
        return Image.open(small)
    if small is not None:
        try:
            with Image.open(small) as said:
                exif = said.getexif()
                exif[0x0112] = 1  # The film's picture is upright already.
                frame.info["exif"] = exif.tobytes()
        except Exception:  # Its picture is enough.
            pass
    return frame


def _frame(path: Path):
    try:
        import cv2
    except ImportError:
        return None
    from PIL import Image
    film = cv2.VideoCapture(str(path))
    try:
        if not film.isOpened():
            return None
        film.set(cv2.CAP_PROP_POS_MSEC, MOMENT_MS)
        read, picture = film.read()
        if not read:  # Shorter than that, or it cannot be sought in.
            film.release()
            film = cv2.VideoCapture(str(path))
            read, picture = film.read()
        return Image.fromarray(picture[:, :, ::-1].copy()) if read and picture is not None else None
    except cv2.error:
        return None
    finally:
        film.release()
