"""« Livre » in the QML page (docs/05 A15, step V4b): presentation/viewers.Book,
an album laid out in pages, turned two by two, in the main window. The
deciding is here (which pages, which frames, what they say); Book.qml
draws it.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from photospaces.core.commented import COMMENTABLE
from photospaces.core.attributes import grouping_of
from photospaces.core.elements import is_decodable
from photospaces.presentation.layouts import PageTemplates
from photospaces.presentation.viewers import BOOK_LAYOUTS, PATTERNS, Book, PageLayout, Template, TextFrame
from photospaces.quick.text import number, plural


class BookView(QObject):
    changed = Signal()
    shownChanged = Signal()

    def __init__(self, page, large_images) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        self.layouts = PageTemplates(page.library.layouts)
        self.settings: QSettings = page.settings
        self.large = large_images
        self.book: Book | None = None
        self.title_text = ""
        self.collection_id: str | None = None  # The album or rule laid out, if any.
        self._kept = ""
        # The page's choices (presentation/viewers.PageLayout), and the template they
        # are, if one (its key: the book's, the person's; "": its own).
        self.key = Book.templates[0]
        self.layout = PageLayout("2-rows")
        self._panel = False  # « Mise en page »: the side panel.
        # Pages of their own, as in a photo collage: number (from 0) → (key, choices).
        self.own_pages: dict[int, tuple[str, PageLayout]] = {}
        self.scope_ = -1  # The page chosen in the panel, -1: the whole book.
        self.chosen: Path | None = None  # The photo chosen: to move it, to write its caption.
        page.controller.layouts_changed.connect(self._layouts_changed)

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
        key = str(self.settings.value("book/template", Book.templates[0]))
        choices = self.settings.value("book/layout")
        if kept:
            grouping = grouping_of(kept["grouping"]) if kept.get("grouping") else None
            key, choices = kept.get("template", ""), kept.get("layout")
        layouts = self.layouts
        if layouts.layout(key) is not None:  # A template by its name (the book's, the person's).
            self.key, self.layout = key, layouts.layout(key)
        elif isinstance(choices, dict):  # A page of its own, not named.
            self.key, self.layout = "", PageLayout.from_dict(choices)
        else:
            self.key, self.layout = Book.templates[0], layouts.layout(Book.templates[0])
        self.own_pages, self.scope_, self.chosen = {}, -1, None
        for at, page in ((kept or {}).get("pages") or {}).items():
            layout = PageLayout.from_dict(page.get("layout") or {})
            self.own_pages[int(at)] = (self._named(page.get("template", ""), layout), layout)
        self.book = Book(elements, self._template(self.key, self.layout), start, grouping=grouping)
        self._lay_out()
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
            album = self.album()
            if album is not None:  # Its order (changed here, or undone).
                rank = {m: k for k, m in enumerate(album.members)}
                self.book.order.sort(key=lambda e: rank.get(e.id, len(rank)))
            self.book.update(e for e in (self.library.get(x.path) for x in self.book.order)
                             if e is not None)
            self._read_captions()
            self.changed.emit()

    def album(self):
        c = self.library.collections.get(self.collection_id) if self.collection_id else None
        return c if c is not None and c.is_album else None

    def _read_captions(self) -> None:
        album = self.album()
        self.book.captions = COMMENTABLE.captions(self.library, album.id if album else None)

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
                                chosen=path == self.chosen,
                                image=self.large.address(path, self.library.edits.get(path))
                                if is_decodable(path) else "")
                frames.append(item)
            n = book.number_of(page)
            found.append({"frames": frames, "number": n, "chosen": n == self.scope_,
                          "own": n in self.own_pages})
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

    # -- « Mise en page »: the page's choices, as in a photo collage ---------------------

    def _template(self, key: str, layout: PageLayout) -> Template:
        own = self.layouts.get(key)
        label = own.name if own is not None else BOOK_LAYOUTS.get(key, ("Ma page",))[0]
        return layout.template(key or "mine", label)

    def _lay_out(self) -> None:
        """The book laid out again by its template and its pages' own."""
        if self.book is not None:
            self.book.page_templates = {n: self._template(k, layout) for n, (k, layout) in self.own_pages.items()}
            self.book.set_template(self._template(self.key, self.layout))

    def _apply(self) -> None:
        """The choices made: the book laid out again; the book's choices kept for next time."""
        self.settings.setValue("book/template", self.key)
        self.settings.setValue("book/layout", self.layout.to_dict())
        self._lay_out()
        self._kept = ""
        self.changed.emit()

    def _layouts_changed(self) -> None:
        """A template of the person kept, renamed, deleted (or undone)."""
        self.key = self._named(self.key, self.layout)  # Deleted: its choices stay (or back: undone).
        self.own_pages = {n: (self._named(k, layout), layout) for n, (k, layout) in self.own_pages.items()}
        self._lay_out()
        self.changed.emit()

    def _current(self) -> tuple[str, PageLayout]:
        """What the panel shows: the page chosen, else the whole book."""
        if self.scope >= 0:
            return self.own_pages.get(self.scope, (self.key, self.layout))
        return self.key, self.layout

    def _set_current(self, key: str, layout: PageLayout) -> None:
        if self.scope >= 0:
            self.own_pages[self.scope] = (key, layout)
        else:
            self.key, self.layout = key, layout
        self._apply()

    # -- the page chosen: the panel's choices are for it alone -----------------------------

    @Property(int, notify=changed)
    def scope(self) -> int:
        """The page chosen (its number, from 0), -1: the whole book."""
        return self.scope_

    @Slot(int)
    def choosePage(self, number: int) -> None:
        """A click on a page: the panel's choices are for it (again: the whole book)."""
        self.scope_ = -1 if number == self.scope_ else number
        self._panel = self._panel or self.scope_ >= 0
        self.changed.emit()

    @Slot()
    def wholeBook(self) -> None:
        self.scope_ = -1
        self.changed.emit()

    @Property(str, notify=changed)
    def scopeText(self) -> str:
        return f"Page {self.scope_ + 1}" if self.scope_ >= 0 else ""

    @Property(bool, notify=changed)
    def pageOwn(self) -> bool:
        """The page chosen has its own layout."""
        return self.scope_ in self.own_pages

    @Slot()
    def likeTheBook(self) -> None:
        """The page chosen laid out as the rest of the book."""
        if self.own_pages.pop(self.scope_, None) is not None:
            self._apply()

    @Property(bool, notify=changed)
    def panel(self) -> bool:
        return self._panel

    @Slot()
    def togglePanel(self) -> None:
        self._panel = not self._panel
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def templates(self):
        """The book's templates, then the person's; the one chosen."""
        key = self._current()[0]
        found = [{"key": k, "label": f"{label} photo{'s' if label != '1' else ''} par page",
                  "own": False, "chosen": k == key} for k, (label, _) in BOOK_LAYOUTS.items()]
        found += [{"key": t.id, "label": t.name, "own": True, "chosen": t.id == key}
                  for t in self.layouts]
        return found

    @Property(str, notify=changed)
    def template(self) -> str:
        return self._current()[0]

    @Property(str, notify=changed)
    def templateName(self) -> str:
        """« 2 photos par page », « Vacances », « Ma page » (not kept yet)."""
        return next((t["label"] for t in self.templates if t["chosen"]), "Ma page (pas encore gardée)")

    @Property("QVariantList", constant=True)
    def patterns(self):
        """The gallery: each pattern drawn small, its cells only."""
        return [{"key": key, "cells": [{"x": f.x, "y": f.y, "w": f.w, "h": f.h} for f in PageLayout(
            key, captions=False, titles=False, margin="narrow").frames()]} for key in PATTERNS]

    @Property("QVariantMap", notify=changed)
    def choices(self):
        return self._current()[1].to_dict()

    @Slot(str, "QVariant")
    def choose(self, name: str, value) -> None:
        """One choice changed (« pattern », « fill », « spacing », « margin »,
        « captions », « titles »): the template it makes now, by name if it
        is one."""
        key, layout = self._current()
        layout = PageLayout.from_dict({**layout.to_dict(), name: value})
        self._set_current(self._named(key, layout), layout)

    def _named(self, key: str, layout: PageLayout) -> str:
        """The template these choices are (``key`` if it still is), "" if none."""
        layouts = self.layouts
        if layouts.layout(key) == layout:
            return key
        return next((k for k in [*BOOK_LAYOUTS, *(t.id for t in layouts)]
                     if layouts.layout(k) == layout), "")

    @Slot(str)
    def chooseTemplate(self, key: str) -> None:
        layout = self.layouts.layout(key)
        if layout is not None:
            self._set_current(key, layout)

    @Slot()
    def keepTemplate(self) -> None:
        """« Garder ce gabarit… »: these choices, named, among the templates."""
        page = self.page

        layout = self._current()[1]

        def keep(name: str) -> None:
            self._set_current(page.controller.create_layout(name, layout), layout)
        page.questions.name("Garder ce gabarit", "Nom du gabarit :", "", "Garder", keep)

    @Slot(str)
    def renameTemplate(self, key: str) -> None:
        own, page = self.layouts.get(key), self.page
        if own is not None:
            page.questions.name("Renommer le gabarit", "Nouveau nom :", own.name, "Renommer",
                                lambda name: page.controller.rename_layout(key, name))

    @Slot(str)
    def deleteTemplate(self, key: str) -> None:
        own, page = self.layouts.get(key), self.page
        if own is not None:
            page.questions.confirm(
                "Supprimer le gabarit", f"Supprimer le gabarit « {own.name} » ?",
                "Les livres qui l'utilisent gardent leur mise en page.", "Supprimer", "Garder",
                lambda: page.controller.delete_layout(key))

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
        self.chooseTemplate(key)

    @Slot(str)
    def choosePhoto(self, path: str) -> None:
        """A click on a photo: chosen (to move it, to write its caption); again: not."""
        self.chosen = None if self.chosen == Path(path) else Path(path)
        self.changed.emit()

    @Property(bool, notify=changed)
    def canEarlier(self) -> bool:
        return self._chosen_index() > 0

    @Property(bool, notify=changed)
    def canLater(self) -> bool:
        i = self._chosen_index()
        return 0 <= i < len(self.book.elements) - 1

    def _chosen_index(self) -> int:
        if self.book is None or self.chosen is None:
            return -1
        return next((k for k, e in enumerate(self.book.elements) if e.path == self.chosen), -1)

    @Slot(int)
    def move(self, step: int) -> None:
        """The photo chosen, earlier (-1) or later (+1) in the book; the
        spread follows it. In an album, its order (a step to undo)."""
        i = self._chosen_index()
        if i < 0 or not 0 <= i + step < len(self.book.elements):
            return
        element = self.book.elements[i]
        self.book.move(element, i + step)
        self.book.go(i + step)
        album = self.album()
        if album is not None:
            self.page.controller.reorder_album(album.id, [e.id for e in self.book.order])
        self._kept = ""
        self.changed.emit()

    @Slot(str)
    def caption(self, path: str) -> None:
        album = self.album()
        if album is not None:
            self.page.write_caption(album.id, Path(path))

    # -- out of the application: PDF, printer, Web page (presentation/outputs) --------------------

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
                                    self.collection_id, book.template, book.grouping,
                                    dict(book.page_templates))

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
        settings = {"template": self.key, "layout": self.layout.to_dict(),
                    "pages": {str(n): {"template": k, "layout": layout.to_dict()}
                              for n, (k, layout) in sorted(self.own_pages.items())},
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
