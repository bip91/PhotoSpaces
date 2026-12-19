"""Previews: what an element shows of itself (docs/05, « Affichages et
aperçus », A13; trait ``Previewable``).

A display (grid, band, list…) asks; the element answers through the decoder
of its type, and knows nothing of the display. The preview gives the
content, never the layout: always the whole picture, upright; cropping it to
a square is the display's business.

One preview per element, in several forms:

- ``proportions``: width / height, known before the image (read with the
  date from the file's header), so that a display can lay out its rows; None
  while not yet read (a display then assumes ``DEFAULT_PROPORTIONS``);
- ``preview(element, max_side, part)``: the image at most ``max_side``
  pixels; ``part`` names a part of the element (a page, a moment of a
  video), None for the whole; None when there is nothing to show;
- ``icon``: the name of its type's icon, for what has no preview.

A decoder per kind lives in ``DECODERS``: a video or PDF decoder (plugins,
docs/01) is one more entry, and every display shows it. No Qt here.
"""

from __future__ import annotations

from typing import Protocol

from .elements import DECODABLE_EXTENSIONS, Element, Kind
from .imaging import load_preview

DEFAULT_PROPORTIONS = 4 / 3  # What a display assumes until the header is read.

ICONS = {Kind.PHOTO: "photo", Kind.VIDEO: "video", Kind.OTHER: "document"}


class Decoder(Protocol):
    def accepts(self, element: Element) -> bool: ...

    def proportions(self, element: Element) -> float | None: ...

    def image(self, element: Element, max_side: int, part: str | None): ...


class PhotoDecoder:
    """Photos Pillow can read (RAW files are photos without a preview, for now)."""

    def accepts(self, element: Element) -> bool:
        return element.extension in DECODABLE_EXTENSIONS

    def proportions(self, element: Element) -> float | None:
        if element.width and element.height:
            return element.width / element.height
        return None

    def image(self, element: Element, max_side: int, part: str | None):
        if part is not None:  # A photo is one picture: no parts.
            return None
        return load_preview(element.path, max_side)


DECODERS: dict[Kind, Decoder] = {Kind.PHOTO: PhotoDecoder()}


def _decoder(element: Element) -> Decoder | None:
    decoder = DECODERS.get(element.kind)
    return decoder if decoder is not None and decoder.accepts(element) else None


def has_preview(element: Element) -> bool:
    """Something to show: else a display draws ``icon``."""
    return _decoder(element) is not None


def proportions(element: Element) -> float | None:
    """Width / height as shown; None without a preview or while not read."""
    decoder = _decoder(element)
    return decoder.proportions(element) if decoder is not None else None


def preview(element: Element, max_side: int, part: str | None = None):
    """The whole picture (or ``part``), upright, RGB, at most ``max_side``
    pixels; None when there is none. Reads the file, never writes it; call
    it from a worker thread."""
    decoder = _decoder(element)
    return decoder.image(element, max_side, part) if decoder is not None else None


def icon(element: Element) -> str:
    return ICONS.get(element.kind, "document")


__all__ = ["DECODERS", "DEFAULT_PROPORTIONS", "Decoder", "ICONS", "PhotoDecoder", "has_preview",
           "icon", "preview", "proportions"]
