"""« Carte » in the QML page (docs/05, « La vue carte »): the photos checked,
or those of the view, as points on a map, one per place (presentation/maps), drawn
like the big view in the same window over the grid, but in the page's own
charter. The map's images come from OpenStreetMap (Qt Location's plugin),
an online service like the others: warned first. All the deciding is here,
testable without QML; QML draws the map and passes clicks on.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core import AllSource, View
from photospaces.presentation.maps import MapPoints, map_points
from photospaces.core.search import Query, TagCriterion
from photospaces.quick.text import number, plural


MIN_ZOOM, MAX_ZOOM = 2.0, 18.0  # The world, a street.


class MapView(QObject):
    changed = Signal()  # Its points.
    shownChanged = Signal()
    refit = Signal()  # Other points, or other photos checked: look again so that they show.
    zoomChanged = Signal()

    def __init__(self, page, cache: Path | None = None) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        self.cache = cache  # Where the map's images are kept (the application's cache).
        self.title_text = ""
        self._paths: list[Path] = []
        self._points: MapPoints | None = None
        self._shown = False
        self._zoom = 5.0
        self._ids: frozenset[str] = frozenset()

    def _service(self):
        return self.page.online.services.for_data("map-tiles")

    def open(self, paths, title: str) -> None:
        """These photos on the map, after the warning (the map's images come from the network)."""
        service = self._service()
        if service is None:
            self.page.questions.tell("Carte", "La carte vient d'Internet : aucun service en ligne n'est choisi.")
            return
        paths = list(paths)
        if not paths:
            return
        self.page.online.warned(service, "", lambda: self.show(paths, title))

    def show(self, paths: list[Path], title: str) -> None:
        """Shown at once (warned already): another view while the map is shown."""
        self._paths, self.title_text = list(paths), title
        self._compute()
        if not self._shown:
            self._shown = True
            self.shownChanged.emit()

    def _compute(self) -> None:
        elements = [e for e in (self.library.get(p) for p in self._paths) if e is not None]
        self._points = map_points(self.library, elements)
        ids = frozenset(p.place for p in self._points.points)
        moved, self._ids = ids != self._ids, ids
        self.changed.emit()
        if moved:  # Other places: all of them in sight, those that overlap apart.
            self.refit.emit()

    def update(self) -> None:
        """The library changed (a place said, a photo to the trash): the points again."""
        if self._shown:
            self._compute()

    def marks_changed(self) -> None:
        """Other photos checked: their points marked, and in sight."""
        if self._shown:
            self.changed.emit()
            self.refit.emit()

    def _checked(self, point) -> bool:
        selection = self.library.selection
        return any(e.path in selection for e in point.elements)

    # -- the zoom: the display zone's slider, the wheel, a pinch -------------------------

    @Property(float, notify=zoomChanged)
    def zoom(self) -> float:
        return self._zoom

    @Slot(float)
    def setZoom(self, zoom: float) -> None:
        zoom = max(MIN_ZOOM, min(MAX_ZOOM, zoom))
        if abs(zoom - self._zoom) > 1e-3:
            self._zoom = zoom
            self.zoomChanged.emit()

    @Slot(int)
    def stepZoom(self, step: int) -> None:
        """« + » and « − »: one level closer or farther."""
        self.setZoom(round(self._zoom) + step)

    @Slot()
    def close(self) -> None:
        if self._shown:
            self._shown = False
            self._ids = frozenset()
            self.shownChanged.emit()

    @Property(bool, notify=shownChanged)
    def shown(self) -> bool:
        return self._shown

    @Property(str, notify=changed)
    def title(self) -> str:
        return self.title_text

    @Property(str, notify=changed)
    def where(self) -> str:
        """« 3 lieux · 120 photos · 40 sans lieu connu »."""
        found = self._points
        if found is None:
            return ""
        on_map = sum(len(p.elements) for p in found.points)
        said = [plural(len(found.points), "lieu", "lieux"), plural(on_map, "photo")]
        if found.unplaced:
            said.append(f"{number(found.unplaced)} sans lieu connu")
        return " · ".join(said)

    @Property("QVariantList", notify=changed)
    def points(self):
        """Each point: where, its name, how many photos, the latest's thumbnail."""
        if self._points is None:
            return []
        keys = self.page.keys
        return [{"place": p.place, "name": p.name, "latitude": p.latitude, "longitude": p.longitude,
                 "area": p.area, "count": len(p.elements), "checked": self._checked(p),
                 "image": keys.address(p.picture.path) if p.picture is not None else ""}
                for p in self._points.points]

    @Slot(int, int, bool, result="QVariantMap")
    def fit(self, width: int, height: int, every: bool = False):
        """Where to look so that the points show, apart: those of the photos
        checked if there are, else (or ``every``: « Tout voir ») all of them;
        {latitude, longitude, zoom}."""
        points = self._points or MapPoints([], 0)
        checked = [p for p in points.points if self._checked(p)] if not every else []
        if checked:
            points = MapPoints(checked, 0)
        latitude, longitude, zoom = points.view(max(width, 1), max(height, 1))
        return {"latitude": latitude, "longitude": longitude, "zoom": zoom}

    @Property(str, constant=True)
    def tiles(self) -> str:
        service = self._service()
        return getattr(service, "host", "") if service is not None else ""

    @Property(str, constant=True)
    def attribution(self) -> str:
        service = self._service()
        return getattr(service, "attribution", "") if service is not None else ""

    @Property(str, constant=True)
    def cacheDir(self) -> str:
        return str(self.cache) if self.cache is not None else ""

    @Slot(str)
    def choose(self, place_id: str) -> None:
        """A click on a point: its photos, on « Photos », by the filter « Lieu : … »."""
        places = self.library.places
        if places.get(place_id) is None:
            return
        self.close()
        page = self.page
        page.setTab("photos")
        page.query = Query().add(TagCriterion(place_id, places.title(place_id)))
        page.set_view(View(AllSource()))
