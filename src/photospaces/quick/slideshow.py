"""« Diaporama » in the QML page (docs/05 A15, step V3): presentation/viewers.Slideshow
shown full screen, moving on with time. The deciding is here (which photo,
which card, when to move on, when it ends); Slideshow.qml draws it.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, QSettings, QTimer, Signal, Slot

from photospaces.core.commented import COMMENTABLE
from photospaces.core.attributes import grouping_of
from photospaces.core.elements import is_decodable
from photospaces.presentation.viewers import Slideshow, TextFrame
from photospaces.quick.text import number, plural

CARD_SECONDS = 3  # A chapter's title card: long enough to read it.


class SlideshowView(QObject):
    changed = Signal()
    shownChanged = Signal()

    def __init__(self, page, large_images) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        self.settings: QSettings = page.settings
        self.large = large_images
        self.show: Slideshow | None = None
        self.title_text = ""
        self._playing = False
        self._ended = False
        self.collection_id: str | None = None  # The album or rule it plays, if any.
        self._kept = ""  # What « Garder » did, said for a moment.
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._tick)

    # -- opening and closing -----------------------------------------------------

    def open(self, paths: list[Path], start: Path | None, title: str,
             collection_id: str | None = None) -> None:
        """``paths`` in their order, from ``start``. From a collection
        (``collection_id``) kept as a slideshow: its seconds and its
        chapters; otherwise the last seconds chosen, the grid's grouping."""
        elements = [e for e in (self.library.get(p) for p in paths) if e is not None]
        if not elements:
            return
        collection = self.library.collections.get(collection_id) if collection_id else None
        grouping = self.page.grid.grouping
        seconds = self.seconds
        kept = collection.view(Slideshow.key) if collection is not None else None
        if kept:
            grouping = grouping_of(kept["grouping"]) if kept.get("grouping") else grouping
            seconds = kept.get("seconds") or seconds
        self.show = Slideshow(elements, start=start, grouping=grouping, seconds=seconds)
        self.collection_id = collection.id if collection is not None else None
        self._read_captions()
        self._kept = ""
        self.title_text = title
        self._ended = False
        self._playing = True
        self._restart()
        self.changed.emit()
        self.shownChanged.emit()

    @Slot()
    def close(self) -> None:
        if self.show is None:
            return
        self.timer.stop()
        self.show = None
        self._playing = False
        self.shownChanged.emit()

    @Property(bool, notify=shownChanged)
    def shown(self) -> bool:
        return self.show is not None

    def update(self) -> None:
        """The library changed: the photos still there."""
        if self.show is not None:
            self.show.update(e for e in (self.library.get(x.path) for x in self.show.order)
                             if e is not None)
            self._read_captions()
            self.changed.emit()

    # -- time ---------------------------------------------------------------------------

    def _restart(self) -> None:
        """The current page's time, from now."""
        self.timer.stop()
        page = self.show.page() if self.show is not None else None
        if self._playing and page is not None:
            self.timer.start(1000 * (CARD_SECONDS if page.card else self.show.seconds))

    def _tick(self) -> None:
        if self.show is None:
            return
        if self.show.can_go_on():
            self.show.next()
        else:
            self._playing, self._ended = False, True  # The end: it stays on the last photo.
        self._restart()
        self.changed.emit()

    @Property(bool, notify=changed)
    def playing(self) -> bool:
        return self._playing

    @Property(bool, notify=changed)
    def ended(self) -> bool:
        return self._ended

    @Slot()
    def toggle(self) -> None:
        """Pause, or go on (from the start again after the end)."""
        if self.show is None:
            return
        if self._ended:
            self.show.restart()
            self._ended = False
        self._playing = not self._playing
        self._restart()
        self.changed.emit()

    @Slot()
    def next(self) -> None:
        if self.show is not None and self.show.can_go_on():
            self.show.next()
            self._restart()
            self.changed.emit()

    @Slot()
    def previous(self) -> None:
        if self.show is not None:
            self._ended = False
            self.show.previous()
            self._restart()
            self.changed.emit()

    @Property(int, notify=changed)
    def seconds(self) -> int:
        if self.show is not None:
            return self.show.seconds
        return int(self.settings.value("slideshow/seconds", 5))

    @Property("QVariantList", constant=True)
    def durations(self):
        return list(Slideshow.durations)

    @Slot(int)
    def setSeconds(self, seconds: int) -> None:
        """Seconds a photo; kept for the next time."""
        self.settings.setValue("slideshow/seconds", seconds)
        if self.show is not None:
            self.show.seconds = seconds
            self._restart()
        self.changed.emit()

    # -- keeping it: a slideshow kept is an album (decided 2026-12-19) -----------------------

    @Property(str, notify=changed)
    def keepText(self) -> str:
        """« Garder » says where: in the collection it plays, or a new album."""
        collection = self.library.collections.get(self.collection_id) if self.collection_id else None
        return f"Garder dans « {collection.name} »" if collection is not None else "Garder en album…"

    @Property(str, notify=changed)
    def kept(self) -> str:
        return self._kept

    @Slot()
    def keep(self) -> None:
        """Its seconds and its chapters, kept with the collection it plays;
        otherwise a new album with its photos, named by the person (asked in
        the main window: the slideshow closes first). One step to undo."""
        show = self.show
        if show is None:
            return
        grouping = show.grouping.key if show.grouping is not None else ""
        collection = self.library.collections.get(self.collection_id) if self.collection_id else None
        if collection is not None:
            self.page.controller.present_collection(collection.id, Slideshow.key,
                                                    seconds=show.seconds, grouping=grouping)
            self._kept = f"Gardé dans « {collection.name} »"
            self.changed.emit()
            return
        paths = [e.path for e in show.elements]
        shown = {"presentation": Slideshow.key, "seconds": show.seconds, "grouping": grouping}
        self.close()
        page = self.page
        page.questions.name(
            "Garder le diaporama", f"Nom du nouvel album ({plural(len(paths), 'photo')}) :",
            self.title_text if self.title_text != "Photos cochées" else "", "Créer l'album",
            lambda name: page.controller.create_album(name, paths, shown))

    # -- what is shown ----------------------------------------------------------------------

    def _address(self, element) -> str:
        if element is None or not is_decodable(element.path):
            return ""
        return self.large.address(element.path, self.library.edits.get(element.path))

    @Property(str, notify=changed)
    def image(self) -> str:
        """The photo shown ("" on a card, or a file without a picture)."""
        page = self.show.page() if self.show is not None else None
        if page is None or page.card or not page.elements:
            return ""
        return self._address(page.elements[0])

    def _read_captions(self) -> None:
        c = self.library.collections.get(self.collection_id) if self.collection_id else None
        self.show.captions = COMMENTABLE.captions(self.library, c.id if c is not None and c.is_album else None)

    @Property(str, notify=changed)
    def caption(self) -> str:
        """What the page's text frames say (the photo's caption in its album, else its comment)."""
        page = self.show.page() if self.show is not None else None
        if page is None or page.card:
            return ""
        return " ".join(t for t in (self.show.text(f, e, page) for f, e in page.frames
                                    if isinstance(f, TextFrame)) if t)

    @Property(str, notify=changed)
    def name(self) -> str:
        """The file's name, for a file without a picture."""
        page = self.show.page() if self.show is not None else None
        return page.elements[0].name if page is not None and page.elements else ""

    @Property(str, notify=changed)
    def ahead(self) -> str:
        """The next photo, read before its turn."""
        coming = self.show.ahead() if self.show is not None else []
        return self._address(coming[0]) if coming else ""

    @Property(str, notify=changed)
    def card(self) -> str:
        """A chapter's title (« Juillet 2024 »), on its card; "" otherwise."""
        page = self.show.page() if self.show is not None else None
        return page.chapter.title if page is not None and page.card and page.chapter else ""

    @Property(str, notify=changed)
    def cardDetail(self) -> str:
        page = self.show.page() if self.show is not None else None
        if page is None or not page.card or page.chapter is None:
            return ""
        return plural(len(page.chapter.elements), "photo")

    @Property(str, notify=changed)
    def where(self) -> str:
        """« 3 sur 19 »."""
        if self.show is None or self.show.page() is None:
            return ""
        first, _, total = self.show.where()
        return f"{self.title_text} · {number(first)} sur {number(total)}"
