"""Displays: how a view shows the members of a container (docs/05,
« Affichages et aperçus », A13).

A display asks the elements for their preview (core/previews.py) and lays
them out; the element knows nothing of the display. Each display is an entry
of ``DISPLAYS``, declaring what it asks for. Only the justified grid exists;
a band or a list will be one more entry, without touching the elements.

The layout itself is pure arithmetic, without Qt: ``justify`` makes rows of
equal height whose widths follow the proportions of the photos, each row
stretched to the full width but the last one of a day.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from . import previews
from .elements import Element

# A very tall or very wide picture still gets a usable tile (the whole
# picture is drawn inside it, never cropped).
MIN_PROPORTIONS = 0.5
MAX_PROPORTIONS = 3.0
NO_PREVIEW_PROPORTIONS = 1.0  # A file without a preview: a square card with its icon.


@dataclass(frozen=True)
class Display:
    key: str
    label: str
    uses_preview: bool  # Asks for images, or only for words.
    crops: bool  # Fits the preview into a fixed shape (a band), or shows it whole.


DISPLAYS = {"grid": Display("grid", "Grille", uses_preview=True, crops=False)}


def tile_proportions(element: Element) -> float:
    """Width / height of the element's tile in a display that shows the whole picture."""
    decoder = previews.decoder_of(element)
    if decoder is None:
        return NO_PREVIEW_PROPORTIONS
    found = decoder.proportions(element) or previews.DEFAULT_PROPORTIONS
    return min(MAX_PROPORTIONS, max(MIN_PROPORTIONS, found))


def justify(proportions: Sequence[float], width: float, height: float,
            gap: float) -> list[tuple[int, int]]:
    """Sizes (width, height) of tiles laid out in rows of equal height.

    Each row takes tiles while they fit at ``height``, then is scaled to fill
    ``width`` exactly (gaps included); of « this tile in the row » and « this
    tile starts the next row », the one whose height stays nearer to
    ``height`` wins. The last row keeps ``height``: two photos alone are not
    blown up. Widths of a full row add up to ``width`` minus its gaps, to
    the pixel.
    """
    sizes: list[tuple[int, int]] = []
    start = 0
    n = len(proportions)
    while start < n:
        # The height at which tiles start..end fill ``width`` exactly is
        # (width - gaps) / (sum of their proportions): a running sum.
        total = proportions[start]
        end = start + 1  # A row holds at least one tile.
        while end < n:
            without = (width - gap * (end - start - 1)) / total
            with_next = (width - gap * (end - start)) / (total + proportions[end])
            if with_next >= height or abs(with_next - height) < abs(without - height):
                total += proportions[end]  # Room for more, or nearer to ``height`` with it.
                end += 1
                if with_next >= height:
                    continue
            break
        row = proportions[start:end]
        fill = width - gap * (len(row) - 1)
        full = end < n or fill / total < height
        sizes += _row_sizes(row, fill / total if full else height, fill if full else None)
        start = end
    return sizes


def _row_sizes(row: Sequence[float], height: float, fill: float | None) -> list[tuple[int, int]]:
    h = max(1, round(height))
    widths = [max(1, round(p * height)) for p in row]
    if fill is not None:  # Rounding must not make the row wrap: the last tile takes the rest.
        widths[-1] = max(1, int(fill) - sum(widths[:-1]))
    return [(w, h) for w in widths]


__all__ = ["DISPLAYS", "Display", "MAX_PROPORTIONS", "MIN_PROPORTIONS", "NO_PREVIEW_PROPORTIONS",
           "justify", "tile_proportions"]
