"""« Livre » in the QML page (docs/05 A15, step V4b): core/viewers.Book,
an album laid out in pages, turned two by two, in the main window. The
deciding is here (which pages, which frames, what they say); Book.qml
draws it.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from photospaces.core.attributes import grouping_of
from photospaces.core.elements import is_decodable
from photospaces.core.viewers import TEMPLATES, Book, TextFrame
from photospaces.ui.text import number, plural


class BookView(QObject):
    changed = Signal()
    shownChanged = Signal()

    def __init__(self, page, large_images) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        self.settings: QSettings = page.settings
        self.large = large_images
        self.book: Book | None = None
        self.title_text = ""
        self.collection_id: str | None = None  # The album or rule laid out, if any.
        self._kept = ""

    # -- opening and closing -----------------------------------------------------

    def open(self, paths: list[Path], start: Path | None, title: str,
             collection_id: str | None = None) -> None:
        """``paths`` in their order, from ``start``. From a collection whose
        book was kept: its template and its chapters; otherwise the last
        template chosen, the grid's grouping."""
        elements = [e for e in (self.library.get(p) for p in paths) if e is not None]
        if not elements:
            return
        collection = self.library.collections.get(collection_id) if collection_id else None
        kept = collection.view(Book.key) if collection is not None else None
        grouping = self.page.grid.grouping
        template = str(self.settings.value("book/template", Book.templates[0]))
        if kept:
            grouping = grouping_of(kept["grouping"]) if kept.get("grouping") else None
            template = kept.get("template") or template
        if template not in Book.templates:
            template = Book.templates[0]
        self.book = Book(elements, template, start, grouping=grouping)
        self.collection_id = collection.id if collection is not None else None
        self.title_text = title
        self._kept = ""
        self._read_captions()
        self.changed.emit()
        self.shownChanged.emit()

    @Slot()
    def close(self) -> None:
        if self.book is None:
            return
        self.book = None
        self.shownChanged.emit()

    @Property(bool, notify=shownChanged)
    def shown(self) -> bool:
        return self.book is not None

    def update(self) -> None:
        """The library or the collections changed: the photos still there, their captions."""
        if self.book is not None:
            self.book.update(e for e in (self.library.get(x.path) for x in self.book.order)
                             if e is not None)
            self._read_captions()
            self.changed.emit()

    def album(self):
        c = self.library.collections.get(self.collection_id) if self.collection_id else None
        return c if c is not None and c.is_album else None

    def _read_captions(self) -> None:
        album = self.album()
        self.book.captions = self.library.collections.captions(album.id) if album else {}

    # -- what is shown -------------------------------------------------------------

    @Property(str, notify=changed)
    def title(self) -> str:
        return self.title_text

    @Property(str, notify=changed)
    def where(self) -> str:
        """« Pages 3 et 4 sur 12 · 24 photos »."""
        if self.book is None or not self.book.elements:
            return ""
        first, last, total = self.book.page_numbers()
        pages = f"Page {number(first)}" if first == last else f"Pages {number(first)} et {number(last)}"
        return f"{pages} sur {number(total)} · {plural(len(self.book.elements), 'photo')}"

    @Property("QVariantList", notify=changed)
    def pages(self):
        """The spread: each page, its frames (parts of the page) with their
        photo or their words; a text frame with nothing to say is left out."""
        book = self.book
        if book is None:
            return []
        found = []
        for page in book.spread():
            frames = []
            for frame, element in page.frames:
                item = {"x": frame.x, "y": frame.y, "w": frame.w, "h": frame.h}
                if isinstance(frame, TextFrame):
                    text = book.text(frame, element, page)
                    if not text:
                        continue
                    item.update(kind=frame.says, text=text,
                                path=str(element.path) if element is not None else "")
                elif element is None:
                    continue
                else:
                    path = element.path
                    item.update(kind="photo", path=str(path), name=element.name, fill=frame.fit == "crop",
                                image=self.large.address(path, self.library.edits.get(path))
                                if is_decodable(path) else "")
                frames.append(item)
            found.append({"frames": frames})
        return found

    @Property("QVariantList", notify=changed)
    def ahead(self):
        """The next spread's photos, read before they are asked for."""
        if self.book is None:
            return []
        return [self.large.address(e.path, self.library.edits.get(e.path))
                for e in self.book.ahead() if is_decodable(e.path)]

    @Property(bool, notify=changed)
    def canBack(self) -> bool:
        return self.book is not None and self.book.can_go_back()

    @Property(bool, notify=changed)
    def canOn(self) -> bool:
        return self.book is not None and self.book.can_go_on()

    @Property("QVariantList", constant=True)
    def templates(self):
        return [{"key": k, "label": TEMPLATES[k].label} for k in sorted(
            Book.templates, key=lambda k: TEMPLATES[k].per_page)]

    @Property(str, notify=changed)
    def template(self) -> str:
        return self.book.template.key if self.book is not None else ""

    @Property(bool, notify=changed)
    def captionable(self) -> bool:
        """An album: a click on a photo writes its caption."""
        return self.album() is not None

    # -- moving and choosing -------------------------------------------------------

    @Slot()
    def next(self) -> None:
        if self.book is not None:
            self.book.next()
            self.changed.emit()

    @Slot()
    def previous(self) -> None:
        if self.book is not None:
            self.book.previous()
            self.changed.emit()

    @Slot(str)
    def setTemplate(self, key: str) -> None:
        if self.book is not None and key in Book.templates:
            self.book.set_template(key)
            self.settings.setValue("book/template", key)
            self.changed.emit()

    @Slot(str)
    def caption(self, path: str) -> None:
        album = self.album()
        if album is not None:
            self.page.write_caption(album.id, Path(path))

    # -- out of the application: PDF, printer, Web page (core/outputs) --------------------

    @Slot(result="QVariantList")
    def outputMenu(self):
        menus = self.page.menus
        menus.start()
        return [menus.item(label, lambda k=key: self.output(k)) for key, label in (
            ("pdf", "Faire un PDF…"), ("print", "Imprimer…"), ("web", "Faire une page Web…"))]

    def output(self, key: str) -> None:
        """This book as it is shown: its photos, template, chapters, captions."""
        book = self.book
        if book is not None:
            self.page.outputs.start(key, [e.path for e in book.elements], self.title_text,
                                    self.collection_id, book.template.key, book.grouping)

    # -- keeping it: a view of an album (decided 2026-12-19) ------------------------------

    @Property(str, notify=changed)
    def keepText(self) -> str:
        collection = self.library.collections.get(self.collection_id) if self.collection_id else None
        return f"Garder dans « {collection.name} »" if collection is not None else "Garder en album…"

    @Property(str, notify=changed)
    def kept(self) -> str:
        return self._kept

    @Slot()
    def keep(self) -> None:
        """Its template and its chapters, kept as a view of the collection it
        lays out; otherwise a new album with its photos."""
        book = self.book
        if book is None:
            return
        settings = {"template": book.template.key,
                    "grouping": book.grouping.key if book.grouping is not None else ""}
        collection = self.library.collections.get(self.collection_id) if self.collection_id else None
        if collection is not None:
            self.page.controller.present_collection(collection.id, Book.key, **settings)
            self._kept = f"Gardé dans « {collection.name} »"
            self.changed.emit()
            return
        paths, page = [e.path for e in book.elements], self.page

        def create(name: str) -> None:
            album = page.controller.create_album(name, paths, {"presentation": Book.key, **settings})
            self.collection_id, self._kept = album.id, f"Gardé dans « {album.name} »"
            self._read_captions()
            self.changed.emit()
        page.questions.name("Garder le livre", f"Nom du nouvel album ({plural(len(paths), 'photo')}) :",
                            self.title_text if self.title_text != "Photos cochées" else "",
                            "Créer l'album", create)
