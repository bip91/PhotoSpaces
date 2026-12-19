"""« Voir en grand » in the QML page (docs/05 A15, step V2): a presentation
of core/viewers (BigView) drawn in the same window, over the grid. All the
deciding is here, testable without QML: which photos, which page, what each
frame shows and which verbs it carries, the Infos panel; QML draws the page
and passes clicks and keys on.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from photospaces.core import traits
from photospaces.core.actions import Target
from photospaces.core.elements import is_decodable
from photospaces.core.metadata import read_info
from photospaces.core.viewers import TEMPLATES, BigView
from photospaces.ui.text import number, short_date
from photospaces.ui.viewerpanels import describe

# Under each photo, its buttons (docs/maquette/Zoom), in pixels: Cocher
# takes the room left, at least CHECK_MIN.
GAP = 10
CHECK_MIN = 120
VERB = 56  # A verb as an icon (the stars, « … »).
TRASH_WORD = 130  # The trash with its word; as an icon: VERB.
EDIT = 116  # « Retoucher ».


class Viewer(QObject):
    changed = Signal()  # The page, its frames, its marks.
    shownChanged = Signal()

    def __init__(self, page, large_images) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        self.settings: QSettings = page.settings
        self.large = large_images  # quick/providers.LargeImages: what each address shows.
        self.presentation: BigView | None = None
        self.title_text = ""
        self.collection_id: str | None = None  # The album or rule shown, if it is one.
        self._panel = str(self.settings.value("viewer/panel", ""))
        self._infos: dict[Path, object] = {}

    # -- opening and closing ---------------------------------------------------

    def open(self, paths: list[Path], start: Path | None, title: str, template: str = "",
             collection_id: str | None = None) -> None:
        """Show ``paths`` in their order from ``start``; ``template``: imposed
        (« one » from a photo), else the last one chosen; ``collection_id``:
        the album or rule shown, if it is one (its slideshow is its own)."""
        elements = [e for e in (self.library.get(p) for p in paths) if e is not None]
        if not elements:
            return
        template = template or str(self.settings.value("viewer/template", "two"))
        self.presentation = BigView(elements, template, start)
        self.title_text = title
        self.collection_id = collection_id
        self._read_captions()
        self.changed.emit()
        self.shownChanged.emit()

    @Slot()
    def close(self) -> None:
        """Back to the grid, on the last photo seen."""
        if self.presentation is None:
            return
        seen = self.presentation.current_element()
        self.presentation = None
        self.shownChanged.emit()
        if seen is not None:
            self.page.grid.set_current(self.page.grid.index_of(seen.path))

    @Property(bool, notify=shownChanged)
    def shown(self) -> bool:
        return self.presentation is not None

    def update(self) -> None:
        """The library changed (a photo to the trash, an undo): the photos still there."""
        if self.presentation is None:
            return
        self.presentation.update(e for e in (self.library.get(x.path) for x in self.presentation.order)
                                 if e is not None)
        self._read_captions()
        self.changed.emit()

    def album(self):
        """The album shown, if it is one: its photos can have their words."""
        c = self.library.collections.get(self.collection_id) if self.collection_id else None
        return c if c is not None and c.is_album else None

    def _read_captions(self) -> None:
        album = self.album()
        self.presentation.captions = self.library.collections.captions(album.id) if album else {}

    def marks_changed(self) -> None:
        if self.presentation is not None:
            self.changed.emit()

    # -- the page -------------------------------------------------------------------

    @Property(str, notify=changed)
    def title(self) -> str:
        return self.title_text

    @Property(str, notify=changed)
    def where(self) -> str:
        """« Photos 3 et 4 sur 19 · 14 août 2024 »."""
        p = self.presentation
        if p is None or p.page() is None:
            return "Il n'y a plus de photo à afficher ici."
        first, last, total = p.where()
        if first == last:
            text = f"Photo {number(first)} sur {number(total)}"
        elif last == first + 1:
            text = f"Photos {number(first)} et {number(last)} sur {number(total)}"
        else:
            text = f"Photos {number(first)} à {number(last)} sur {number(total)}"
        days = {e.date.date() for e in p.page().elements}
        if len(days) == 1:
            text += f" · {short_date(days.pop())}"
        return text

    @Property("QVariantList", notify=changed)
    def templates(self):
        """The choice of templates: « 1 », « 2 », « 4 »."""
        return [{"key": k, "label": TEMPLATES[k].label} for k in BigView.templates]

    @Property(str, notify=changed)
    def template(self) -> str:
        return self.presentation.template.key if self.presentation else ""

    @Property("QVariantList", notify=changed)
    def frames(self):
        """Each frame of the page: where it is (parts of the page), the photo
        it shows, its marks, whether it is the current one."""
        p = self.presentation
        page = p.page() if p is not None else None
        if page is None:
            return []
        current = p.current_element()
        found = []
        for slot, (frame, element) in enumerate(page.frames):
            item = {"slot": slot, "x": frame.x, "y": frame.y, "w": frame.w, "h": frame.h,
                    "empty": element is None}
            if element is not None:
                path = element.path
                item.update({
                    "path": str(path), "name": element.name,
                    "image": self.large.address(path, self.library.edits.get(path))
                    if is_decodable(path) else "",
                    "checked": path in self.library.selection,
                    "checkable": self.page.grid.checks,
                    "stars": self.library.stars(path),
                    "current": len(page.elements) > 1 and element == current,
                    "caption": p.captions.get(element.id, ""),
                })
            found.append(item)
        return found

    @Property(bool, notify=changed)
    def canBack(self) -> bool:
        return self.presentation is not None and self.presentation.can_go_back()

    @Property(bool, notify=changed)
    def canOn(self) -> bool:
        return self.presentation is not None and self.presentation.can_go_on()

    def _row(self, element, stars: int, width: int) -> tuple[list[dict], list, bool]:
        """The buttons under a photo ``width`` pixels wide, in the mockup's
        order: Cocher, the photo's own verbs (by its traits: the stars, then
        the trash), Retoucher, « … ». What does not fit goes to « … »: first
        the trash's word, then Retoucher, then the verbs from the last.
        Returns (buttons, verbs left for « … », Retoucher left for it)."""
        actions = self.page.actions
        left, right = (
            [s for s in side if s.id != BigView.action]
            for side in actions.photo_suggester(element).for_bar())
        verbs = right + left
        state = {"stars": stars}
        has_menu = bool(actions.photo_suggester(element).for_photo())

        def size(shown, word, edit, out):
            n = 1 + len(shown) + edit + (1 if (out or not edit or has_menu) else 0)
            return (CHECK_MIN + sum(TRASH_WORD if word and s.id == "trash" else VERB for s in shown)
                    + (EDIT if edit else 0) + VERB * (n - 1 - len(shown) - edit) + GAP * n)

        shown, out, word, edit = list(verbs), [], True, True
        while size(shown, word, edit, out) > width:
            if word and any(s.id == "trash" for s in shown):
                word = False
            elif edit:
                edit = False
            elif shown:
                out.insert(0, shown.pop())
            else:
                break
        found = [{"kind": "check", "width": CHECK_MIN}]
        for s in shown:
            trash = s.id == "trash"
            found.append({"kind": "verb", "key": s.id, "icon": s.icon_in_bar(state), "tint": s.tint,
                          "tip": s.tip or s.name, "text": "Corbeille" if trash and word else "",
                          "width": TRASH_WORD if trash and word else VERB})
        if edit:
            found.append({"kind": "edit", "width": EDIT})
        if out or not edit or has_menu:
            found.append({"kind": "more", "width": VERB})
        return found, out, not edit

    @Slot(str, int, int, result="QVariantList")
    def buttons(self, path: str, stars: int, width: int):
        """The buttons under a photo (``_row``). ``stars``: so QML asks again
        when they change."""
        element = self.library.get(Path(path))
        return self._row(element, stars, width)[0] if element is not None else []

    @Slot(str, int, result="QVariantList")
    def menu(self, path: str, width: int):
        """« … » under a photo: what had no room first, then the actions on a photo."""
        element = self.library.get(Path(path))
        menus, actions = self.page.menus, self.page.actions
        menus.start()
        if element is None:
            return []
        _, out, edit_out = self._row(element, self.library.stars(element.path), width)
        items = [menus.item("Retoucher…", lambda: self._edit(element.path))] if edit_out else []
        album = self.album()
        if album is not None:  # Its words in this album.
            items.insert(0, menus.item("Légende…", lambda: self.caption(str(element.path))))
        target = Target((element.path,), one=True)
        items += [actions._line(s, target=target)
                  for s in actions.photo_suggester(element).for_photo(out)]
        return items

    @Slot(str)
    def caption(self, path: str) -> None:
        """Write the photo's caption in the album shown."""
        album, element = self.album(), self.library.get(Path(path))
        if album is None or element is None:
            return
        before = self.presentation.captions.get(element.id, "")
        page = self.page
        page.questions.question(
            "name", "Légende", f"Ce que dit cette photo dans « {album.name} » :", "",
            "Garder", "Ne rien faire", before,
            lambda ok, text: page.controller.set_caption(album.id, element.path, text)
            if ok and text.strip() != before else None)

    @Slot(str, str)
    def trigger(self, key: str, path: str) -> None:
        """A frame's verb, on its photo alone."""
        self.page.actions.item(key).trigger_on_path(Path(path))

    # -- moving and choosing ------------------------------------------------------------

    @Slot()
    def next(self) -> None:
        if self.presentation is not None:
            self.presentation.next()
            self.changed.emit()

    @Slot()
    def previous(self) -> None:
        if self.presentation is not None:
            self.presentation.previous()
            self.changed.emit()

    def go_to(self, path: Path) -> None:
        if self.presentation is not None:
            self.presentation.go_to(path)
            self.changed.emit()

    @Slot(str)
    def setTemplate(self, key: str) -> None:
        if self.presentation is not None and key in BigView.templates:
            self.presentation.set_template(key)
            self.settings.setValue("viewer/template", key)
            self.changed.emit()

    @Slot(str)
    def choose(self, path: str) -> None:
        """A click on a frame: its photo becomes the current one (the panel follows)."""
        if self.presentation is not None:
            self.presentation.choose(Path(path))
            self.changed.emit()

    @Slot(str)
    def toggleCheck(self, path: str) -> None:
        if self.page.grid.checks:
            self.page.controller.toggle(Path(path))

    def _current_path(self) -> Path | None:
        element = self.presentation.current_element() if self.presentation else None
        return element.path if element is not None else None

    @Slot()
    def toggleCurrent(self) -> None:
        """Space: check or uncheck the current photo."""
        path = self._current_path()
        if path is not None:
            self.toggleCheck(str(path))

    @Slot()
    def trashCurrent(self) -> None:
        """Delete: the current photo to the trash; the next one takes its place."""
        path = self._current_path()
        if path is not None:
            self.trigger("trash", str(path))

    @Slot()
    def slideshow(self) -> None:
        """« Diaporama » from here: the same photos, from the current one."""
        p = self.presentation
        if p is not None:
            self.page.slideshow.open([e.path for e in p.elements], self._current_path(), self.title_text,
                                     self.collection_id)

    @Slot(str)
    def edit(self, path: str) -> None:
        """« Retoucher » under a photo."""
        self._edit(Path(path))

    def _edit(self, path: Path) -> None:
        """The Widgets view and its panel, until the editing page (step V2b)
        is made."""
        p = self.presentation
        if p is None:
            return
        self.page._show_big([e.path for e in p.elements], path, self.title_text, per_page=1)
        if self.page.big_view is not None:
            self.page.big_view.show_panel("edit")

    # -- the Infos panel --------------------------------------------------------------------

    @Property(str, notify=changed)
    def panel(self) -> str:
        return self._panel if self.presentation is not None else ""

    @Slot(str)
    def togglePanel(self, key: str) -> None:
        """« Infos »: shown or hidden (I); kept for the next time."""
        self._panel = "" if self._panel == key else key
        self.settings.setValue("viewer/panel", self._panel)
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def info(self):
        """The current photo's sections (one per trait, then « Propriétés »):
        [{title, rows: [{label, value}]}]."""
        if self.panel != "info":
            return []
        path = self._current_path()
        element = self.library.get(path) if path is not None else None
        if element is None:
            return []
        if path not in self._infos:
            try:
                self._infos[path] = read_info(path)
            except OSError:
                self._infos[path] = None
        info = self._infos[path]
        if info is None:
            return [{"title": element.name, "rows": [{"label": "", "value": "Ce fichier n'a pas pu être lu."}]}]
        sections = describe(info, element, self.library.edits.get(path),
                            traits.provenance(self.library, element))
        return [{"title": title, "rows": [{"label": label, "value": value} for label, value in rows]}
                for title, rows in sections]

    @Property(str, notify=changed)
    def subject(self) -> str:
        """The photo the panel speaks of."""
        path = self._current_path()
        return path.name if path is not None and self.panel else ""

    @Property(str, notify=changed)
    def counts(self) -> str:
        """« 6 cochées · 9 à la corbeille », as in the mockup."""
        checked, trashed = len(self.library.selection), self.library.trash_count()
        parts = [f"{number(checked)} cochée{'s' if checked > 1 else ''}"] if checked else []
        if trashed:
            parts.append(f"{number(trashed)} à la corbeille")
        return " · ".join(parts)
