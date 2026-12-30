"""The map view (docs/05, « La vue carte », 2026-12-20): the photos shown,
or those checked, as points on a map, one per place.

A photo located (core/places) is drawn at its place; at a place without
coordinates (made by hand), in the point of the nearest place above it that
has some (a point whose photos are all there is drawn as an area). What is not located is only counted. The
points, their photos and where to look are decided here; the interface only
draws them.

No Qt.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from photospaces.core.elements import Element
    from photospaces.core.library import Library


@dataclass
class Point:
    place: str  # The place it stands for (its identity).
    name: str
    latitude: float
    longitude: float
    area: bool = False  # Its photos all at places made by hand in it: somewhere in it.
    elements: list = field(default_factory=list)  # Its photos, the latest first.

    @property
    def picture(self):
        """The photo shown beside it: its latest."""
        return self.elements[0] if self.elements else None


@dataclass
class MapPoints:
    points: list[Point]
    unplaced: int  # Photos without a place, or at a place with no coordinates anywhere above.

    def bounds(self) -> tuple[float, float, float, float] | None:
        """South, west, north, east, around every point."""
        if not self.points:
            return None
        lats = [p.latitude for p in self.points]
        lons = [p.longitude for p in self.points]
        return min(lats), min(lons), max(lats), max(lons)

    def view(self, width: int, height: int) -> tuple[float, float, float]:
        """The centre and the zoom (web Mercator, tiles of 256 px) that show every point in
        ``width`` × ``height`` pixels, a margin around; a single point: a town's scale."""
        bounds = self.bounds()
        if bounds is None:
            return 46.6, 2.4, 5.0  # France.
        south, west, north, east = bounds
        lat, lon = (south + north) / 2, (west + east) / 2
        if (north - south) < 1e-6 and (east - west) < 1e-6:
            return lat, lon, 12.0

        def y(latitude: float) -> float:
            s = math.sin(math.radians(max(-85.0, min(85.0, latitude))))
            return 0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)
        span_x = (east - west) / 360
        span_y = abs(y(south) - y(north))
        fit = 0.7  # A margin: the points' pictures and names stay inside.
        zooms = []
        if span_x > 0:
            zooms.append(math.log2(width * fit / (256 * span_x)))
        if span_y > 0:
            zooms.append(math.log2(height * fit / (256 * span_y)))
        centre = 0.5 - (y(south) + y(north)) / 2  # Back from Mercator, for the centre.
        lat = math.degrees(math.atan(math.sinh(2 * math.pi * centre)))
        return lat, lon, max(2.0, min(14.0, min(zooms)))


def map_points(library: Library, elements: Iterable[Element]) -> MapPoints:
    """The points of these photos: one per place with coordinates."""
    places = library.places
    located = places.located()
    points: dict[str, Point] = {}
    anchor: dict[str, tuple[str, bool] | None] = {}  # Place → the place it is drawn at, area or not.

    def drawn_at(place_id: str):
        if place_id not in anchor:
            found = None
            for i, place in enumerate(reversed(places.chain(place_id))):
                if places.coordinates(place.id) is not None:
                    found = (place.id, i > 0)
                    break
            anchor[place_id] = found
        return anchor[place_id]
    unplaced = 0
    for element in sorted(elements, key=lambda e: e.sort_key, reverse=True):
        place_id = located.get(element.id)
        at = drawn_at(place_id) if place_id is not None else None
        if at is None:
            unplaced += 1
            continue
        # A place by hand (« Port de la Houle ») counts in the point of the place it is in:
        # drawn there, the two would cover each other; « Lieu : Cancale » finds it anyway.
        point = points.get(at[0])
        if point is None:
            latitude, longitude = places.coordinates(at[0])
            point = points[at[0]] = Point(at[0], places.get(at[0]).name, latitude, longitude, True)
        point.area = point.area and at[1]  # Only somewhere in it, until a photo is at it.
        point.elements.append(element)
    return MapPoints(sorted(points.values(), key=lambda p: -len(p.elements)), unplaced)
