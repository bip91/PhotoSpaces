"""Entry point of the QML trial: a library, its main page, and measurements."""

from __future__ import annotations

import argparse
import hashlib
import os
import random
import resource
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

START = time.perf_counter()

from PySide6.QtCore import (  # noqa: E402
    Property, QAbstractListModel, QByteArray, QModelIndex, QObject, QRectF, QSize, Qt, QTimer,
    QUrl, Signal, Slot,
)
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPixmap  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickImageProvider, QQuickWindow  # noqa: E402

from photospaces.core import Library, ThumbnailCache  # noqa: E402
from photospaces.core.containers import column  # noqa: E402
from photospaces.core.displays import justify, tile_proportions  # noqa: E402
from photospaces.core.elements import Kind  # noqa: E402
from photospaces.core.index import Index  # noqa: E402
from photospaces.core.search import Query, parse_term  # noqa: E402
from photospaces.core.views import AllSource, View, group_by_day  # noqa: E402
from photospaces.ui import icons, style  # noqa: E402
from photospaces.ui.gcguard import MainThreadGarbageCollector  # noqa: E402
from photospaces.ui.text import day_title, number, plural  # noqa: E402

ROW_HEIGHT = 190  # Tiles' height, as the Widgets grid's 176 plus the mockup's air.
GAP = 12
HEADER_HEIGHT = 64


class Rows(QAbstractListModel):
    """The grid as a list of rows: a day's header, or a row of justified tiles.
    QML's ListView recycles row delegates: only the visible ones exist."""

    KIND, TITLE, COUNT, TILES, HEIGHT = range(Qt.ItemDataRole.UserRole + 1, Qt.ItemDataRole.UserRole + 6)

    def __init__(self, bridge: Bridge) -> None:
        super().__init__()
        self.bridge = bridge
        self.rows: list[dict] = []

    def roleNames(self):
        return {self.KIND: QByteArray(b"kind"), self.TITLE: QByteArray(b"title"),
                self.COUNT: QByteArray(b"count"), self.TILES: QByteArray(b"tiles"),
                self.HEIGHT: QByteArray(b"rowHeight")}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        row = self.rows[index.row()]
        if role == self.KIND:
            return row["kind"]
        if role == self.TITLE:
            return row.get("title", "")
        if role == self.COUNT:
            return row.get("count", "")
        if role == self.HEIGHT:
            return row["height"]
        if role == self.TILES:
            selection = self.bridge.library.selection
            return [{"id": i, "w": w, "h": h, "checked": self.bridge.paths[i] in selection,
                     "name": self.bridge.names[i], "photo": self.bridge.has_image[i]}
                    for i, w, h in row.get("tiles", ())]  # A header: none.
        return None

    def set_rows(self, rows: list[dict]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def changed(self, row: int) -> None:
        index = self.index(row)
        self.dataChanged.emit(index, index, [self.TILES])


class Bridge(QObject):
    """What the page reads and calls."""

    checkedChanged = Signal()
    columnChanged = Signal()
    viewChanged = Signal()
    benchFinished = Signal()

    def __init__(self, library: Library, synthetic: bool) -> None:
        super().__init__()
        self.library = library
        self.synthetic = synthetic
        self.model = Rows(self)
        self.view = View(AllSource())
        self.width = 0
        self.days: list[tuple] = []  # (title, count, ids, proportions)
        self.paths: list[Path] = []
        self.names: list[str] = []
        self.has_image: list[bool] = []
        self.row_of: dict[int, int] = {}
        self.layout_ms = 0.0
        self.view_ms = 0.0
        self._sources = {}
        self._column: list[dict] = []
        self._end: list[dict] = []
        self._current = "all"
        self._build_column()
        self._set_elements()

    # -- the column of views --------------------------------------------------

    def _build_column(self) -> None:
        lines, end = [], []
        for section, entries in column(self.library):
            target = end if section.key == "end" else lines
            if section.label:
                target.append({"kind": "section", "label": section.label, "key": "", "count": "",
                               "depth": 0, "emphasis": False, "icon": ""})

            def add(entry, depth):
                self._sources[entry.key] = entry.source
                target.append({"kind": "entry", "label": entry.label, "key": entry.key,
                               "count": number(entry.count) if entry.count is not None else "",
                               "depth": depth, "emphasis": entry.emphasis, "icon": entry.icon or ""})
                if depth == 0:
                    for child in entry.children:
                        add(child, 1)
            for entry in entries:
                add(entry, 0)
        self._column, self._end = lines, end
        self.columnChanged.emit()

    @Property("QVariantList", notify=columnChanged)
    def column(self):
        return self._column

    @Property("QVariantList", notify=columnChanged)
    def columnEnd(self):
        return self._end

    @Property(str, notify=viewChanged)
    def current(self):
        return self._current

    @Property(str, notify=viewChanged)
    def viewLabel(self):
        return self.view.label

    @Property(str, notify=viewChanged)
    def shownCount(self):
        return plural(len(self.paths), "photo")

    @Slot(str)
    def chooseView(self, key: str) -> None:
        source = self._sources.get(key)
        if source is None:
            return
        self._current = key
        self.view = View(source, self.view.query)
        self._set_elements()

    @Slot(str)
    def search(self, text: str) -> None:
        criterion = parse_term(text)
        self.view = self.view.with_query(Query((criterion,)) if criterion else Query())
        self._set_elements()

    # -- the grid ---------------------------------------------------------------

    def _set_elements(self) -> None:
        t = time.perf_counter()
        elements = self.view.elements(self.library)
        self.paths = [e.path for e in elements]
        self.names = [e.name for e in elements]
        self.has_image = [e.kind is Kind.PHOTO for e in elements]
        self.days, i = [], 0
        for day, group in group_by_day(elements):
            ids = list(range(i, i + len(group)))
            i += len(group)
            self.days.append((day_title(day), plural(len(group), "photo"), ids,
                              [tile_proportions(e) for e in group]))
        self.view_ms = (time.perf_counter() - t) * 1000
        self._layout()
        self.viewChanged.emit()

    @Slot(int)
    def setWidth(self, width: int) -> None:
        if width != self.width and width > 100:
            self.width = width
            self._layout()

    def _layout(self) -> None:
        if not self.width:
            return
        t = time.perf_counter()
        rows, row_of = [], {}
        for title, count, ids, proportions in self.days:
            rows.append({"kind": "day", "title": title, "count": count, "height": HEADER_HEIGHT})
            sizes = justify(proportions, self.width, ROW_HEIGHT, GAP)
            tiles, x = [], 0
            for i, (w, h) in zip(ids, sizes):
                if tiles and x + w > self.width + 1:
                    rows.append({"kind": "tiles", "tiles": tiles, "height": tiles[0][2] + GAP})
                    tiles, x = [], 0
                tiles.append((i, w, h))
                row_of[i] = len(rows)
                x += w + GAP
            if tiles:
                rows.append({"kind": "tiles", "tiles": tiles, "height": tiles[0][2] + GAP})
        self.row_of = row_of
        self.model.set_rows(rows)
        self.layout_ms = (time.perf_counter() - t) * 1000

    @Slot()
    def benchDone(self) -> None:
        self.benchFinished.emit()

    @Property(QObject, constant=True)
    def rows(self):
        return self.model

    # -- checks -------------------------------------------------------------------

    @Slot(int)
    def toggle(self, i: int) -> None:
        self.library.selection.toggle(self.paths[i])
        self.model.changed(self.row_of[i])
        self.checkedChanged.emit()

    @Slot(int)
    def checkDay(self, row: int) -> None:
        """« Tout cocher » of a day: the rows under its header."""
        changed = []
        for r in range(row + 1, len(self.model.rows)):
            if self.model.rows[r]["kind"] != "tiles":
                break
            changed.append(r)
            self.library.selection.check_all(self.paths[i] for i, _, _ in self.model.rows[r]["tiles"])
        for r in changed:
            self.model.changed(r)
        self.checkedChanged.emit()

    @Slot()
    def clearChecks(self) -> None:
        self.library.selection.clear()
        self.model.dataChanged.emit(self.model.index(0), self.model.index(len(self.model.rows) - 1))
        self.checkedChanged.emit()

    @Property(str, notify=checkedChanged)
    def checkedText(self):
        n = len(self.library.selection)
        return f"{plural(n, 'photo')} {'cochées' if n > 1 else 'cochée'}"

    @Property(int, notify=checkedChanged)
    def checkedCount(self):
        return len(self.library.selection)


class Thumbnails(QQuickImageProvider):
    """Thumbnails, asked by the grid's Image items with asynchronous: true:
    Qt then calls this from its own loading threads, never the main one."""

    def __init__(self, bridge: Bridge, cache: ThumbnailCache) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image,
                         QQuickImageProvider.Flag.ForceAsynchronousImageLoading)
        self.bridge = bridge
        self.cache = cache

    def requestImage(self, id_, size, requested):
        i = int(id_.split("/")[0])
        path = self.bridge.paths[i]
        if self.bridge.synthetic:
            image = QImage(240, 180, QImage.Format.Format_RGB32)
            digest = hashlib.md5(str(path).encode()).digest()
            image.fill(QColor.fromHsv(digest[0] * 360 // 256, 40 + digest[1] % 50, 150 + digest[2] % 70))
            time.sleep(0.002)  # About what reading a cached thumbnail costs.
        else:
            thumb = self.cache.get(path)
            image = QImage(str(thumb)) if thumb else QImage()
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image


class Icons(QQuickImageProvider):
    """The bar's icons, drawn by ui/icons: « trash/#8E3A17 »."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Pixmap)

    def requestPixmap(self, id_, size, requested):
        name, _, colour = id_.partition("/")
        side = 56
        pixmap = QPixmap(side, side)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        getattr(icons, name)(painter, QRectF(2, 2, side - 4, side - 4), QColor(colour or style.TEXT))
        painter.end()
        if size is not None:
            size.setWidth(side)
            size.setHeight(side)
        return pixmap


def synthetic_library(n: int) -> Library:
    """N photos that do not exist, with random dates and proportions."""
    random.seed(1)
    root = Path(tempfile.mkdtemp(prefix="quick-trial-")) / "Photos"
    root.mkdir()
    files, dates = [], []
    start = datetime(2015, 1, 1)
    shapes = [(4000, 3000)] * 6 + [(3000, 4000)] * 3 + [(4000, 2250), (3000, 3000)]
    for i in range(n):
        path = root / f"{2015 + i * 12 // n}" / f"IMG_{i:05}.jpg"
        moment = start + timedelta(seconds=random.randrange(12 * 365 * 86400))
        stamp = moment.timestamp()
        files.append((path, os.stat_result((0o100644, 0, 0, 1, 0, 0, 1000 + i, stamp, stamp, stamp))))
        dates.append((path, moment, random.choice(shapes)))
    library = Library()
    library.add_folder(root)
    library.refresh(root, files=files)
    library.apply_dates(dates)
    while library.register_identities(root, 2000):
        pass
    return library


def folder_library(folder: Path, cache_dir: Path) -> Library:
    """A real folder, read only: index and universe of the trial apart from the app's."""
    library = Library(index=Index(cache_dir / "quick-index.sqlite"))
    root = library.add_folder(folder)
    library.refresh(root, read_dates=True)
    while library.register_identities(root, 2000):
        pass
    return library


class Bench(QObject):
    """Frame times while the grid scrolls from top to bottom."""

    def __init__(self, window: QQuickWindow, bridge: Bridge, timings: dict) -> None:
        super().__init__()
        self.window, self.bridge, self.timings = window, bridge, timings
        self.frames: list[float] = []
        self.first_frame = None
        window.frameSwapped.connect(self._frame)

    def _frame(self) -> None:
        now = time.perf_counter()
        if self.first_frame is None:
            self.first_frame = now
            self.timings["premier affichage (depuis le lancement)"] = (now - START) * 1000
        if getattr(self, "recording", False):
            self.frames.append(now)

    def start(self) -> None:
        self.recording = True

    def stop(self) -> None:
        self.recording = False
        gaps = sorted((b - a) * 1000 for a, b in zip(self.frames, self.frames[1:]))
        t = self.timings
        if gaps:
            t["défilement : images par seconde"] = len(gaps) / (sum(gaps) / 1000)
            t["défilement : image médiane (ms)"] = gaps[len(gaps) // 2]
            t["défilement : 95e centile (ms)"] = gaps[int(len(gaps) * 0.95)]
            t["défilement : images > 33 ms (saccades)"] = sum(g > 33 for g in gaps)
        t["vue « Toutes les photos » (ms)"] = self.bridge.view_ms
        t["rangées pour la largeur (ms)"] = self.bridge.layout_ms
        t["mémoire max (Mo)"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        for key, value in t.items():
            print(f"   {key} : {value:,.1f}".replace(",", " "))
        QGuiApplication.quit()


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m photospaces.quick")
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--synthetic", type=int, default=0)
    parser.add_argument("--bench", action="store_true")
    parser.add_argument("--speed", type=int, default=2500, help="px/s while benching")
    parser.add_argument("--shot", type=Path, help="save a picture of the window and quit")
    args = parser.parse_args()

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication(sys.argv)
    app.setApplicationDisplayName("Photothèque")
    collector = MainThreadGarbageCollector(app)  # noqa: F841  See ui/gcguard.
    style.load_bundled_fonts()

    timings: dict[str, float] = {}
    t = time.perf_counter()
    cache = ThumbnailCache()
    if args.synthetic:
        library = synthetic_library(args.synthetic)
    elif args.folder:
        library = folder_library(args.folder.expanduser(), cache.folder.parent)
    else:
        parser.error("a folder, or --synthetic N")
    timings[f"bibliothèque ({len(library.elements())} éléments, ms)"] = (time.perf_counter() - t) * 1000

    bridge = Bridge(library, synthetic=bool(args.synthetic))
    engine = QQmlApplicationEngine()
    engine.addImageProvider("thumb", Thumbnails(bridge, cache))
    engine.addImageProvider("icon", Icons())
    engine.rootContext().setContextProperty("app", bridge)
    engine.rootContext().setContextProperty("colours", {
        k.lower(): v for k, v in vars(style).items() if isinstance(v, str) and v.startswith("#")})
    engine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "Main.qml")))
    if not engine.rootObjects():
        return 1
    window = engine.rootObjects()[0]
    print(f"   rendu : {window.rendererInterface().graphicsApi().name}")
    bench = Bench(window, bridge, timings)

    if args.shot:
        def shoot():
            window.grabWindow().save(str(args.shot))
            QGuiApplication.quit()
        QTimer.singleShot(2500, shoot)
    if args.bench:
        grid = window.findChild(QObject, "grid")
        bridge.benchFinished.connect(bench.stop)

        def go():
            bench.start()
            grid.setProperty("benchSpeed", args.speed)  # The grid starts scrolling.
        QTimer.singleShot(3000, go)
    code = app.exec()
    del engine
    return code


if __name__ == "__main__":
    sys.exit(main())
