"""The justified grid (docs/05, A13): rows of equal height, widths following
the photos' proportions, full rows filling the width to the pixel."""

from pathlib import Path

import pytest

from photospaces.core import Element, Kind
from photospaces.presentation.displays import (
    MAX_PROPORTIONS, MIN_PROPORTIONS, justify, tile_proportions,
)


def rows_of(sizes):
    rows = []
    for w, h in sizes:
        if rows and rows[-1][0] == h:
            rows[-1][1].append(w)
        else:
            rows.append((h, [w]))
    return rows


@pytest.mark.parametrize("width", [500, 683, 900, 1171, 1366])
def test_full_rows_fill_the_width_exactly(width):
    proportions = [4 / 3, 3 / 4, 3.0, 1.0, 16 / 9, 4 / 3, 3 / 4, 4 / 3, 2.0, 4 / 3, 3 / 4] * 3
    sizes = justify(proportions, width, 176, 6)
    assert len(sizes) == len(proportions)
    rows = rows_of(sizes)
    for height, widths in rows[:-1]:
        assert sum(widths) + 6 * (len(widths) - 1) == width  # To the pixel: never wraps.
    for height, widths in rows:
        assert sum(widths) + 6 * (len(widths) - 1) <= width


def test_widths_follow_the_proportions():
    sizes = justify([4 / 3, 3 / 4, 4 / 3], 2000, 180, 6)  # One last row: not stretched.
    assert sizes == [(240, 180), (135, 180), (240, 180)]


def test_the_last_row_is_not_blown_up():
    """Two photos alone keep the row height; a full row before them is stretched."""
    sizes = justify([4 / 3] * 7, 900, 180, 6)
    rows = rows_of(sizes)
    assert rows[-1][0] == 180 and len(rows) == 2
    assert sum(rows[0][1]) + 6 * (len(rows[0][1]) - 1) == 900


def test_a_panorama_wider_than_the_view_is_shrunk():
    ((w, h),) = justify([3.0], 300, 180, 6)
    assert w <= 300 and h == 100


def element(name, kind=Kind.PHOTO, width=None, height=None):
    return Element(Path("/p") / name, Path("/p"), name, kind, 1, 0.0, 0.0,
                   width=width, height=height)


def test_tile_proportions():
    assert tile_proportions(element("a.jpg", width=400, height=300)) == 4 / 3
    assert tile_proportions(element("a.jpg")) == 4 / 3  # Not read yet: assumed.
    assert tile_proportions(element("a.jpg", width=1000, height=100)) == MAX_PROPORTIONS
    assert tile_proportions(element("a.jpg", width=100, height=1000)) == MIN_PROPORTIONS
    assert tile_proportions(element("menu.pdf", Kind.OTHER)) == 1.0  # A square card.



def test_a_day_that_fits_on_one_row_is_laid_out_at_once_as_the_walk_would():
    import random
    from photospaces.presentation.displays import _walk, justify_rows
    rng = random.Random(7)
    for _ in range(3000):
        proportions = [rng.choice([4 / 3, 3 / 4, 3 / 2, 1.0, 16 / 9, 0.5]) for _ in range(rng.randint(1, 12))]
        width, height = rng.randint(300, 2000), rng.randint(100, 300)
        assert justify_rows(proportions, width, height, 12) == _walk(proportions, width, height, 12)
