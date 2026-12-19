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

A decoder is not an object of the universe: it is the code that reads a
**file format** (Pillow for JPEG, PNG, HEIC; later rawpy for RAW, ffmpeg for
videos, a renderer for PDF). It implements the trait ``Previewable`` (the
traits it serves are in ``traits``) for the formats it reads. The decoder
used for an element is chosen by the format of the file that represents it,
not by the element's kind: a RAW and a JPEG are both photos, not read alike.
``register`` adds one (plugins, docs/01), and every display shows its
formats. No Qt here.
"""

from __future__ import annotations

from typing import Protocol

from .elements import DECODABLE_EXTENSIONS, Element, Kind
from .imaging import load_preview

DEFAULT_PROPORTIONS = 4 / 3  # What a display assumes until the header is read.

ICONS = {Kind.PHOTO: "photo", Kind.VIDEO: "video", Kind.OTHER: "document"}


class Decoder(Protocol):
    extensions: frozenset[str]  # The formats it reads, by extension (lower case, with the dot).
    traits: tuple[str, ...]  # The traits it implements for them.

    def proportions(self, element: Element) -> float | None: ...

    def image(self, element: Element, max_side: int, part: str | None): ...


class PillowDecoder:
    """The formats Pillow (and pillow-heif) reads. RAW files are photos it
    does not read: without a preview, for now."""

    extensions = DECODABLE_EXTENSIONS
    traits = ("Previewable",)

    def proportions(self, element: Element) -> float | None:
        if element.width and element.height:
            return element.width / element.height
        return None

    def image(self, element: Element, max_side: int, part: str | None):
        if part is not None:  # A photo is one picture: no parts.
            return None
        return load_preview(element.path, max_side)


DECODERS: dict[str, Decoder] = {}  # By extension.


def register(decoder: Decoder) -> None:
    """A decoder reads its formats from now on (a later one wins a format)."""
    for extension in decoder.extensions:
        DECODERS[extension] = decoder


register(PillowDecoder())


def decoder_of(element: Element) -> Decoder | None:
    """The decoder of the element's format; None: it has no preview."""
    return DECODERS.get(element.extension)


def has_preview(element: Element) -> bool:
    """Something to show: else a display draws ``icon``."""
    return decoder_of(element) is not None


def proportions(element: Element) -> float | None:
    """Width / height as shown; None without a preview or while not read."""
    decoder = decoder_of(element)
    return decoder.proportions(element) if decoder is not None else None


def preview(element: Element, max_side: int, part: str | None = None):
    """The whole picture (or ``part``), upright, RGB, at most ``max_side``
    pixels; None when there is none. Reads the file, never writes it; call
    it from a worker thread."""
    decoder = decoder_of(element)
    return decoder.image(element, max_side, part) if decoder is not None else None


def icon(element: Element) -> str:
    return ICONS.get(element.kind, "document")


__all__ = ["DECODERS", "DEFAULT_PROPORTIONS", "Decoder", "ICONS", "PillowDecoder", "decoder_of",
           "has_preview", "icon", "preview", "proportions", "register"]
