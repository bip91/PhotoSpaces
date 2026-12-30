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

from photospaces.core import previews
from photospaces.core.elements import Element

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


# The page's displays (docs/05, « Accès aux vues », 2026-12-20): the same
# view, the column and the search kept; chosen at the top right.
DISPLAYS = {"grid": Display("grid", "Grille", uses_preview=True, crops=False),
            "large": Display("large", "En grand", uses_preview=True, crops=False),
            "map": Display("map", "Carte", uses_preview=True, crops=True),
            # The current photo, its tools on the right (decided 2026-12-20).
            "retouch": Display("retouch", "Retouche", uses_preview=True, crops=False)}


def tile_proportions(element: Element) -> float:
    """Width / height of the element's tile in a display that shows the whole
    picture. Kept on the element: it depends on it alone (its size, its
    format's decoder), and a new size makes a new element (perf review,
    2026-12-19: asked for every element at every view)."""
    known = element.tile_proportions
    if known is None:
        known = _proportions(element)
        object.__setattr__(element, "tile_proportions", known)
    return known


def _proportions(element: Element) -> float:
    decoder = previews.decoder_of(element)
    if decoder is None:
        return NO_PREVIEW_PROPORTIONS
    found = decoder.proportions(element) or previews.DEFAULT_PROPORTIONS
    return min(MAX_PROPORTIONS, max(MIN_PROPORTIONS, found))


def justify(proportions: Sequence[float], width: float, height: float,
            gap: float) -> list[tuple[int, int]]:
    """Sizes (width, height) of tiles laid out in rows of equal height (see
    ``justify_rows``)."""
    return [(w, h) for widths, h in justify_rows(proportions, width, height, gap) for w in widths]


def justify_rows(proportions: Sequence[float], width: float, height: float,
                 gap: float) -> list[tuple[list[int], int]]:
    """Tiles laid out in rows of equal height: each row, its tiles' widths
    and its height (a grid keeps rows, not a tuple per tile).

    Each row takes tiles while they fit at ``height``, then is scaled to fill
    ``width`` exactly (gaps included); of « this tile in the row » and « this
    tile starts the next row », the one whose height stays nearer to
    ``height`` wins. The last row keeps ``height``: two photos alone are not
    blown up. Widths of a full row add up to ``width`` minus its gaps, to
    the pixel.
    """
    n = len(proportions)
    if n and (width - gap * (n - 1)) >= height * sum(proportions):
        # All of them fit at ``height``: one row, the last, not stretched.
        # Most days (a few photos): no walk tile by tile (perf review,
        # 2026-12-19). Exact: if all fit, every first part fits too, and the
        # walk below would take them all.
        return [_row_sizes(proportions, height, None)]
    return _walk(proportions, width, height, gap)


def _walk(proportions: Sequence[float], width: float, height: float,
          gap: float) -> list[tuple[list[int], int]]:
    """``justify_rows`` tile by tile."""
    rows: list[tuple[list[int], int]] = []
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
        rows.append(_row_sizes(row, fill / total if full else height, fill if full else None))
        start = end
    return rows


def _row_sizes(row: Sequence[float], height: float, fill: float | None) -> tuple[list[int], int]:
    # round(p * height) for each tile, in C (perf review, 2026-12-19); no
    # tile narrower than a pixel, looked at once a row.
    widths = list(map(round, map(float(height).__mul__, row)))
    if min(widths) < 1:
        widths = [max(1, w) for w in widths]
    if fill is not None:  # Rounding must not make the row wrap: the last tile takes the rest.
        widths[-1] = max(1, int(fill) - sum(widths[:-1]))
    return widths, max(1, round(height))


__all__ = ["DISPLAYS", "Display", "MAX_PROPORTIONS", "MIN_PROPORTIONS", "NO_PREVIEW_PROPORTIONS",
           "justify", "justify_rows", "tile_proportions"]
