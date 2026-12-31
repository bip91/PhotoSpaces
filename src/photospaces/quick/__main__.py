"""The application, QML interface.

    python -m photospaces.quick [folders…]      the photo library (the universe,
                                                 settings and index of the person)
    python -m photospaces.quick --apart FOLDER  a folder read on its own: universe in
                                                 memory, index and settings apart
    python -m photospaces.quick --synthetic N   N photos that do not exist
    --bench: scroll the whole grid and print the measurements; --shot FILE: a picture.
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

START = time.perf_counter()

from PySide6.QtCore import QObject, QProcess, QRect, QSettings, QTimer, QUrl, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

from photospaces.core import Library, ThumbnailCache  # noqa: E402
from photospaces.core.online import the_services  # noqa: E402
from photospaces.core.index import Index  # noqa: E402
from photospaces.core.menuentry import MenuEntry, menu_entry  # noqa: E402
from photospaces.core.releases import installation  # noqa: E402
from photospaces.packaged import command, own_modules  # noqa: E402
from photospaces.quick import style  # noqa: E402
from photospaces.quick.gcguard import MainThreadGarbageCollector  # noqa: E402

from .display import DEFAULT_FONT_SIZE  # noqa: E402
from .page import MainPage  # noqa: E402
from .providers import FaceImages, Icons, ThumbKeys, ThumbMaker, Thumbnails  # noqa: E402
from .single import Single, Unanswered, bring_forward, name_of, shown_already  # noqa: E402

HERE = Path(__file__).parent


class ThumbWatch(QObject):
    """How long each tile of the grid waits for its photo (--bench): from the
    moment it asks to the moment the photo is there."""

    def __init__(self) -> None:
        super().__init__()
        self.waits: list[float] = []
        self.recording = False
        self._asked: dict[str, float] = {}  # By photo: a tile made again keeps the first time.

    @Slot(str)
    def asked(self, photo: str) -> None:
        if self.recording:
            self._asked.setdefault(photo, time.perf_counter())

    @Slot(str)
    def shown(self, photo: str) -> None:
        start = self._asked.pop(photo, None)
        if self.recording and start is not None:
            self.waits.append((time.perf_counter() - start) * 1000)


def load(page: MainPage, keys: ThumbKeys, cache: ThumbnailCache, synthetic: bool,
         watch: ThumbWatch | None = None):
    """The QML page, with its images and colours."""
    engine = QQmlApplicationEngine()
    maker = ThumbMaker(keys, engine)  # The grid's thumbnails still to make, not in Qt's one queue.
    page.grid.seen_by = maker.seen
    engine.addImageProvider("thumb", Thumbnails(keys, cache, synthetic, maker))
    engine.thumb_maker = maker
    page.large_images.thumbnails = cache  # A photo whose disk is unplugged, shown large.
    engine.addImageProvider("icon", Icons())
    page.large_images.synthetic = synthetic
    engine.addImageProvider("large", page.large_images)
    faces = FaceImages(keys, cache, maker)
    page.grid.next_by = faces.ahead  # The faces of the rows below, cut before one comes to them.
    page.controller.before_look = maker.wait_quiet
    page.controller.after_look["faces"] = faces.keep
    engine.addImageProvider("face", faces)
    context = engine.rootContext()
    context.setContextProperty("page", page)
    context.setContextProperty("thumbWatch", watch)
    context.setContextProperty("thumbMaker", maker)
    context.setContextProperty("colours", {
        k.lower(): v for k, v in vars(style).items() if isinstance(v, str) and v.startswith("#")})
    engine.load(QUrl.fromLocalFile(str(HERE / "Main.qml")))
    return engine


def synthetic_library(n: int) -> Library:
    """N photos that do not exist, with random dates and proportions."""
    random.seed(1)
    root = Path(tempfile.mkdtemp(prefix="quick-synthetic-")) / "Photos"
    root.mkdir()
    files, dates = [], []
    start = datetime(2014, 1, 1)
    shapes = [(4000, 3000)] * 6 + [(3000, 4000)] * 3 + [(4000, 2250), (3000, 3000)]
    for i in range(n):
        moment = start + timedelta(seconds=random.randrange(12 * 365 * 86400))
        path = root / f"{moment.year}" / f"IMG_{i:05}.jpg"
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


class Bench(QObject):
    """Frame times while the grid scrolls from top to bottom."""

    def __init__(self, window, page: MainPage, timings: dict, watch: ThumbWatch) -> None:
        super().__init__()
        self.window, self.page, self.timings, self.watch = window, page, timings, watch
        self.frames: list[float] = []
        self.first = None
        self.recording = False
        window.frameSwapped.connect(self._frame)
        page.benchFinished.connect(self.stop)

    def _frame(self) -> None:
        now = time.perf_counter()
        if self.first is None:
            self.first = now
            self.timings["premier affichage (depuis le lancement, ms)"] = (now - START) * 1000
        if self.recording:
            self.frames.append(now)

    def start(self, speed: int, jump: int = 0) -> None:
        self.recording = self.watch.recording = True
        grid = self.window.findChild(QObject, "grid")
        grid.setProperty("benchJump", jump) if jump else grid.setProperty("benchSpeed", speed)

    def stop(self) -> None:
        self.recording = self.watch.recording = False
        waits = sorted(self.watch.waits)
        if waits:
            self.timings["photos montrées pendant le défilement"] = len(waits)
            self.timings["attente d'une photo : médiane (ms)"] = waits[len(waits) // 2]
            self.timings["attente d'une photo : 95e centile (ms)"] = waits[int(len(waits) * 0.95)]
            self.timings["attente d'une photo : la plus longue (ms)"] = waits[-1]
        gaps = sorted((b - a) * 1000 for a, b in zip(self.frames, self.frames[1:]))
        t = self.timings
        if gaps:
            t["défilement : images par seconde"] = len(gaps) / (sum(gaps) / 1000)
            t["défilement : image médiane (ms)"] = gaps[len(gaps) // 2]
            t["défilement : 95e centile (ms)"] = gaps[int(len(gaps) * 0.95)]
            t["défilement : images > 33 ms (saccades)"] = sum(g > 33 for g in gaps)
        import resource  # Not on Windows.
        t["mémoire max (Mo)"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        for key, value in t.items():
            print(f"   {key} : {value:,.1f}".replace(",", " "))
        QGuiApplication.quit()


def backup(engine, policy) -> str | None:
    """A failed backup must not stop the application, nor go unnoticed: what
    went wrong, to be said, or None."""
    from photospaces.engine import BackupError, backup_now, maybe_backup, mounts, prune

    try:
        if any(fs is None and path.is_dir() for path, _, fs in mounts(engine)):
            # Volumes of the POC, about to go onto their disk's (core/library): a copy first.
            backup_now(engine, policy.folder)
            prune(policy.folder, policy.keep)
        else:
            maybe_backup(engine, policy)
    except (BackupError, OSError) as error:
        return str(error)
    return None


def backup_before_uniting(engine, policy):
    """What the controller asks before it makes one photo of several files: a
    backup of the universe as it was, the first time ever. False: not done."""
    from photospaces.engine import BackupError, backup_now, prune

    def ready() -> bool:
        if engine.meta("replicas_backup") is None:
            try:
                backup_now(engine, policy.folder)
                prune(policy.folder, policy.keep)
            except (BackupError, OSError) as error:
                print(f"La copie de vos noms, albums et retouches n'a pas pu être faite : {error}", file=sys.stderr)
                return False
            engine.set_meta("replicas_backup", "done")
        return True
    return ready


def alone(text: str) -> int:
    """Say something before the page can be shown, in a window of its own."""
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"text": text})
    engine.loadData(rb"""
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
ApplicationWindow {
    id: win
    required property string text
    visible: true; width: 480; height: 200; title: "Phototh\u00e8que"
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 24; spacing: 16
        Label { text: win.text; wrapMode: Text.Wrap; Layout.fillWidth: true; font.pixelSize: 16 }
        Button { text: "Fermer"; Layout.alignment: Qt.AlignRight; onClicked: Qt.quit() }
    }
}
""")
    QGuiApplication.instance().exec()
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m photospaces.quick")
    parser.add_argument("folders", nargs="*", type=Path)
    parser.add_argument("--apart", action="store_true",
                        help="universe in memory, index and settings apart: nothing of the app's")
    parser.add_argument("--synthetic", type=int, default=0)
    parser.add_argument("--bench", action="store_true")
    parser.add_argument("--speed", type=int, default=2500, help="px/s while benching")
    parser.add_argument("--jump", type=int, default=0, metavar="N",
                        help="while benching, jump N screens every quarter of a second instead")
    parser.add_argument("--shot", type=Path, help="save a picture of the window and quit")
    parser.add_argument("--tab", choices=("photos", "tags"), default="photos", help="the tab shown first")
    parser.add_argument("--xmp", type=Path, metavar="DOSSIER",
                        help="write the recipes in XMP sidecars beside the photos inside this folder only (a trial)")
    parser.add_argument("--display", choices=("grid", "large", "map", "retouch"), default="grid",
                        help="open on this display of the page")
    parser.add_argument("--universe", metavar="NOM",
                        help="open another universe than the person's own, beside it, with its own data, "
                             "cache and settings (core/universes; also PHOTOSPACES_UNIVERSE)")
    parser.add_argument("--kind", choices=("people", "things", "places", "events", "data"), default="people",
                        help="the kind of tag the tab « Étiquettes » shows first")
    args = parser.parse_args(argv)
    apart = args.apart or bool(args.synthetic)
    from photospaces.core import universes
    try:
        if args.universe:
            universes.choose(args.universe)
        other = universes.chosen()
    except universes.UniverseNameError as error:
        parser.error(str(error))

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")  # Our look, not the system's.
    QGuiApplication.setDesktopFileName("photospaces")  # Before: the desktop is told once, as it starts.
    with own_modules():
        app = QGuiApplication(sys.argv[:1])  # No widgets: everything is drawn by QML.
    app.setOrganizationName("PhotoSpaces")
    app.setApplicationName(f"PhotoSpaces{universes.suffix()}")  # Its settings apart: « PhotoSpaces-tempo ».
    app.setApplicationDisplayName(f"PhotoSpaces — {other}" if other else "PhotoSpaces")
    # Its icon in the desktop's bar (X11: the window's; Wayland, menus: photospaces.desktop,
    # core/menuentry).
    app.setWindowIcon(QIcon(str(HERE / "icons" / "photospaces.svg")))
    collector = MainThreadGarbageCollector(app)  # noqa: F841  See quick/gcguard.
    style.setup_application(app)  # In French, Inter, and our colours whatever the system's theme.

    cache = ThumbnailCache()
    engine_ = index = backup_policy = backup_failed = single = None
    if apart:
        settings = QSettings(str(Path(tempfile.mkdtemp(prefix="quick-settings-")) / "s.ini"),
                             QSettings.Format.IniFormat)
    else:
        settings = QSettings()
    style.apply_font_size(int(settings.value("font_size", DEFAULT_FONT_SIZE)))

    timings: dict[str, float] = {}
    t = time.perf_counter()
    if args.synthetic:
        library = synthetic_library(args.synthetic)
    elif apart:
        library = Library(index=Index(cache.folder.parent / "quick-index.sqlite"))
    else:
        from photospaces.core.collections import default_data_dir
        from photospaces.core.thumbnails import default_cache_dir
        from photospaces.core.photolibrary import open_universe
        from photospaces.engine import CACHE_FILE, UNIVERSE_FILE, NewerUniverseError, default_backup_policy, take_staged

        from photospaces.core.safekeeping import SecondDisk

        data_dir = default_data_dir()
        try:  # Open already: its window, with the folders asked for.
            if shown_already(name_of(data_dir), args.folders):
                return 0
        except Unanswered:
            return alone("La photothèque est déjà ouverte, mais elle ne répond pas. "
                         "Attendez un peu, ou fermez-la avant de la rouvrir.")
        single = Single(name_of(data_dir))
        take_staged(data_dir / UNIVERSE_FILE, default_cache_dir() / CACHE_FILE)  # « Reprendre une copie… ».
        try:
            engine_ = open_universe(data_dir, default_cache_dir())
        except NewerUniverseError:
            return alone("Cette photothèque a été enregistrée par une version plus récente "
                         "du logiciel. Installez cette version pour l'ouvrir.")
        backup_policy = default_backup_policy(data_dir)
        backup_failed = backup(engine_, backup_policy)
        index = Index()
        library = Library(index=index, engine=engine_, poc_data=data_dir)

    keys = ThumbKeys()
    # The recognisers, each with its cache (apart beside the separate index); none for
    # photos that do not exist. Their models are loaded only while they run.
    from photospaces.core.faces import FaceCache, FaceRecogniser
    from photospaces.core.objects import ObjectCache, ObjectRecogniser
    from photospaces.core.recognition import Recognition, models_dir
    caches = cache.folder.parent
    prefix = "quick-" if apart else ""
    recognition = None if args.synthetic else Recognition(models_dir(caches), [
        FaceRecogniser(FaceCache(caches / f"{prefix}faces.sqlite")),
        ObjectRecogniser(ObjectCache(caches / f"{prefix}objects.sqlite")),
    ])
    # Apart or synthetic: PDFs and Web pages beside the separate index, not in the real « Sorties ».
    page = MainPage(library, keys, settings, outputs=cache.folder.parent / "quick-sorties" if apart else None,
                    recognition=recognition, online=the_services(),
                    map_cache=cache.folder.parent / ("quick-carte" if apart else "carte"),
                    sent=cache.folder.parent / "quick-presse-papiers" if apart else None,
                    online_files=cache.folder.parent / ("quick-en-ligne" if apart else "en-ligne"))
    page.mirror.tidy()  # Before any folder is opened.
    from photospaces.core.sidecar import SidecarWriter
    if not apart:  # Where the person says so, disk by disk (« Jamais » until then).
        page.beside.writer = SidecarWriter(library)
    if args.xmp:  # Only inside the folder said.
        from photospaces.core.paths import within
        folder = args.xmp.expanduser().resolve()
        if not folder.is_dir():
            parser.error(f"--xmp : {folder} n'est pas un dossier")
        page.beside.writer = SidecarWriter(library, within(folder), scope=f"folder:{folder}")
    if apart and not args.synthetic:
        for folder in args.folders:  # Read at once: the measurements start from a full grid.
            root = library.add_folder(folder.expanduser())
            if root is not None:
                library.refresh(root, read_dates=True)
                while library.register_identities(root, 2000):
                    pass
        page.refresh(keep_position=False)
        page.column.rebuild()
    elif not apart:
        page.folders.restore()
        for folder in args.folders:  # « photospaces ~/Images »
            page.folders.open(folder.expanduser())
    else:
        page.refresh(keep_position=False)
        page.column.rebuild()
    timings[f"bibliothèque ({len(library.elements())} éléments, ms)"] = (time.perf_counter() - t) * 1000

    page.set_tag_kind(args.kind)
    if args.display != "grid":
        QTimer.singleShot(800, lambda: page.show_as(args.display))
    page.setTab(args.tab)
    watch = ThumbWatch() if args.bench else None
    engine = load(page, keys, cache, bool(args.synthetic), watch)
    if not engine.rootObjects():
        return 1
    window = engine.rootObjects()[0]
    geometry = settings.value("quick/geometry")
    if isinstance(geometry, QRect) and geometry.isValid():
        window.setGeometry(geometry)
    bench = Bench(window, page, timings, watch or ThumbWatch())
    if engine_ is not None:
        page.controller.before_uniting = backup_before_uniting(engine_, backup_policy)
        QTimer.singleShot(5000, page.safekeeping.start)
        QTimer.singleShot(3000, page.importing.start)
        if not args.shot:
            entry = MenuEntry() if other else menu_entry(command(), HERE / "photospaces.desktop",
                                                         HERE / "icons" / "photospaces.svg")
            QTimer.singleShot(600, lambda: page.welcome.start(entry))
        QTimer.singleShot(10_000, lambda: page.updates.start(installation(data_dir)))

        def asked_again(folders: list[Path], token: str) -> None:
            bring_forward(window, token)
            for folder in folders:
                page.folders.open(folder)
        single.asked.connect(asked_again)
    if backup_failed:
        QTimer.singleShot(0, lambda: page.questions.tell(
            "Noms, albums, retouches", "La copie de vos noms, albums et retouches n'a pas pu être faite.", backup_failed))

    if args.shot:
        def shoot():
            window.grabWindow().save(str(args.shot))
            QGuiApplication.quit()
        QTimer.singleShot(int(os.environ.get("PHOTOSPACES_SHOT_MS", "2500")), shoot)
    if args.bench:
        print(f"   rendu : {window.rendererInterface().graphicsApi().name}")
        QTimer.singleShot(3000, lambda: bench.start(args.speed, args.jump))
    again = False
    try:
        code = app.exec()
    finally:
        again = page.updates.restarting
        if single is not None:
            single.close()  # Started now, another one opens it itself.
        if not apart:
            settings.setValue("quick/geometry", window.geometry())
        page.stop()
        engine.thumb_maker.stop()  # Its workers done before the page goes.
        del engine
        if index is not None:
            index.close()
        if engine_ is not None:
            failed = backup(engine_, backup_policy)
            if failed:  # The window is closed: nowhere else to say it.
                print(f"La copie de vos noms, albums et retouches n'a pas pu être faite : {failed}", file=sys.stderr)
            SecondDisk(engine_).at_close(backup_policy.folder)
            engine_.close()
    if again:  # The new version (quick/updates), once all is closed.
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        program, *more = command()
        QProcess.startDetached(program, more)
    return code


if __name__ == "__main__":
    sys.exit(main())
