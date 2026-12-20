"""« Carte » in the QML page (docs/05, « La vue carte »): the photos checked,
or those of the view, as points on a map, one per place (core/maps), drawn
like the big view in the same window over the grid, but in the page's own
charter. The map's images come from OpenStreetMap (Qt Location's plugin),
an online service like the others: warned first. All the deciding is here,
testable without QML; QML draws the map and passes clicks on.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core import AllSource, View
from photospaces.core.maps import MapPoints, map_points
from photospaces.core.search import Query, TagCriterion
from photospaces.ui.text import number, plural


class MapView(QObject):
    changed = Signal()  # Its points.
    shownChanged = Signal()

    def __init__(self, page, cache: Path | None = None) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        self.cache = cache  # Where the map's images are kept (the application's cache).
        self.title_text = ""
        self._paths: list[Path] = []
        self._points: MapPoints | None = None
        self._shown = False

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
        self.page.online._warned(service, "", lambda: self.show(paths, title))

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
        self.changed.emit()

    def update(self) -> None:
        """The library changed (a place said, a photo to the trash): the points again."""
        if self._shown:
            self._compute()

    @Slot()
    def close(self) -> None:
        if self._shown:
            self._shown = False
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
                 "area": p.area, "count": len(p.elements),
                 "image": f"image://thumb/{keys(p.picture.path)}" if p.picture is not None else ""}
                for p in self._points.points]

    @Slot(int, int, result="QVariantMap")
    def fit(self, width: int, height: int):
        """Where to look so that every point shows: {latitude, longitude, zoom}."""
        points = self._points or MapPoints([], 0)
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
