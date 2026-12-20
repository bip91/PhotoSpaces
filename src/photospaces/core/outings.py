"""The outings (docs/05, « Les lieux »): photos taken in one go, camera by
camera, cut where the camera rested more than ``GAP``. Computed, never in
the universe: what places and events will propose from (« Peut-être :
Cancale » to the rest of an outing one of its photos was placed in).

Measured on ~/Images (2026-12-20, 2 102 dated photos, 29 cameras): the gaps
between two photos of a camera are under 15 min or over a day, rarely in
between (128 of 2 029 between 15 min and 4 h); at one hour, 66 outings of 5
photos or more hold 85 % of the photos. Several places in one afternoon fall
in one outing: what the photos show (core/things) will cut it, later.

A photo without a capture date is in none (its file's date says when it was
copied, not taken). Photos naming no camera are cut together, as one.

No Qt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import groupby

GAP = timedelta(hours=1)


@dataclass(frozen=True, eq=False)
class Outing:
    camera: str | None
    start: datetime  # Its first photo, the camera's clock corrected.
    end: datetime
    elements: tuple  # In the order they were taken.


def outings(elements, offsets: dict | None = None, gap: timedelta = GAP) -> list[Outing]:
    """The outings of these elements, by their start; ``offsets``: the
    cameras' clock corrections, by model (core/cameras.Cameras.offsets)."""
    offsets = offsets or {}
    dated = [(e.camera or "", e.taken_at + offsets.get(e.camera, timedelta()), e)
             for e in elements if e.taken_at is not None]
    dated.sort(key=lambda t: (t[0], t[1], t[2].name))
    found = []
    for camera, shots in groupby(dated, key=lambda t: t[0]):
        run = []
        for item in shots:
            if run and item[1] - run[-1][1] > gap:
                found.append(_outing(camera, run))
                run = []
            run.append(item)
        found.append(_outing(camera, run))
    return sorted(found, key=lambda o: (o.start, o.camera or ""))


def _outing(camera: str, run: list) -> Outing:
    return Outing(camera or None, run[0][1], run[-1][1], tuple(e for _, _, e in run))


def outing_of(found: list[Outing]) -> dict:
    """Each element's outing, by its path."""
    return {e.path: o for o in found for e in o.elements}
