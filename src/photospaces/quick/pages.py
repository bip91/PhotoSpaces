"""Pictures in a little page, as one pastes them in a message: themselves, not where they are."""

from __future__ import annotations

import base64
import html
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

MOST = 20  # No more in a page: it is held in memory.
SHOWN_AT = 640  # Their longest side on the screen; the picture itself is whole.


def page_of(files: Sequence[Path], pictures: Sequence[bytes]) -> str:
    return "\n".join(map(_one, files, pictures))


def _one(file: Path, picture: bytes) -> str:
    size = QImage.fromData(picture).size()
    if max(size.width(), size.height()) > SHOWN_AT:
        size = size.scaled(SHOWN_AT, SHOWN_AT, Qt.AspectRatioMode.KeepAspectRatio)
    return (f'<p><img src="data:image/jpeg;base64,{base64.b64encode(picture).decode()}" '
            f'alt="{html.escape(file.stem)}" width="{size.width()}" height="{size.height()}"></p>')


__all__ = ["MOST", "page_of"]
