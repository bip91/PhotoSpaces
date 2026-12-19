"""« Voir en grand »: 1, 2 or 4 photos side by side, each with its own
Cocher, ★ and Corbeille. Closed by « Fermer », never by a cross. « Infos »
and « Retoucher » open a panel at the right, for the current photo.

A photo is shown as its edit recipe makes it; the original is never modified.

The viewer walks a fixed list of paths. A photo put in the trash leaves the
list as shown, and comes back if the trash is undone.
"""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, QRunnable, QSettings, QSize, QThreadPool, QUrl, Qt, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget,
)

from photospaces.core import Element, Kind, Recipe
from photospaces.core.edits import render
from photospaces.core.elements import is_decodable
from photospaces.core.metadata import FileInfo, read_info

from photospaces.core.library import STARS

from . import icons, style
from .text import number, plural, short_date
from .viewerpanels import EditPanel, InfoPanel, dimensions

PREVIEW_SIDE = 2400
CACHE_SIZE = 12


# -- background decoding -----------------------------------------------------


class _ImageSignals(QObject):
    done = Signal(object, QImage, object)  # (path, recipe), image, full size


class _ImageJob(QRunnable):
    def __init__(self, key: tuple[Path, Recipe], signals: _ImageSignals) -> None:
        super().__init__()
        self.key, self.signals = key, signals

    def run(self) -> None:
        path, recipe = self.key
        rendered = render(path, PREVIEW_SIDE, recipe)
        if rendered is None:
            result, size = QImage(), None
        else:
            image, size = rendered
            data = image.tobytes()
            result = QImage(data, image.width, image.height, 3 * image.width,
                            QImage.Format.Format_RGB888).copy()
        self.signals.done.emit(self.key, result, size)


class ImageLoader(QObject):
    """Photos as shown, by (path, recipe): a new recipe is a new image."""

    ready = Signal(object)  # Path

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self._images: OrderedDict[tuple[Path, Recipe], tuple[QImage, object]] = OrderedDict()
        self._pending: set[tuple[Path, Recipe]] = set()
        self._signals = _ImageSignals()
        self._signals.done.connect(self._on_done)

    def image(self, path: Path, recipe: Recipe = Recipe()) -> QImage | None:
        """The image if decoded (null if it can't be); otherwise None, and it is asked for."""
        entry = self.entry(path, recipe)
        return entry[0] if entry is not None else None

    def entry(self, path: Path, recipe: Recipe = Recipe()) -> tuple[QImage, object] | None:
        """(image, full size of the edited photo), or None while it is decoded."""
        key = (path, recipe)
        if key in self._images:
            self._images.move_to_end(key)
            return self._images[key]
        if key not in self._pending:
            self._pending.add(key)
            self.pool.start(_ImageJob(key, self._signals))
        return None

    def stop(self) -> None:
        self.pool.clear()
        self.pool.waitForDone()

    def _on_done(self, key: tuple[Path, Recipe], image: QImage, size) -> None:
        self._pending.discard(key)
        self._images[key] = (image, size)
        while len(self._images) > CACHE_SIZE:
            self._images.popitem(last=False)
        self.ready.emit(key[0])


# -- one photo ---------------------------------------------------------------


class PhotoArea(QWidget):
    """The photo, scaled to fit; a ring when it is the one the keyboard acts on."""

    clicked = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.image: QImage | None = None
        self.message = ""
        self.current = False
        # An edited photo is drawn at most at its own size, so that a smaller
        # photo is seen smaller; an original fills the room.
        self.edited = False
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(200, 150)

    def show_image(self, image: QImage | None, message: str = "", edited: bool = False) -> None:
        self.image, self.message, self.edited = image, message, edited
        self.update()

    def mousePressEvent(self, event) -> None:
        self.clicked.emit()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        if self.image is not None and not self.image.isNull():
            size = self.image.size().scaled(area.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
            if self.edited and size.width() > self.image.width():
                size = self.image.size()
            target = QRectF(0, 0, size.width(), size.height())
            target.moveCenter(area.center())
            painter.drawImage(target, self.image)
            frame = target
        else:
            painter.setPen(QColor(style.DARK_MUTED))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                             self.message)
            frame = area
        if self.current:
            painter.setPen(QPen(QColor("#9DB8F2"), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(frame.adjusted(-2, -2, 2, 2), 6, 6)


class Slot(QWidget):
    """One photo and its own verbs."""

    chosen = Signal(object)  # Slot

    def __init__(self, viewer: BigView) -> None:
        super().__init__()
        self.viewer = viewer
        self.element: Element | None = None
        self.shown_path: Path | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.photo = PhotoArea()
        self.photo.clicked.connect(lambda: self.chosen.emit(self))
        layout.addWidget(self.photo, 1)

        self.caption = QLabel()
        self.caption.setObjectName("muted")
        self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.caption)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch()
        self.check = QPushButton()
        self.check.setObjectName("check")
        self.check.setCheckable(True)
        self.check.setMinimumWidth(140)
        self.check.clicked.connect(self._toggle)
        buttons.addWidget(self.check)
        self.star = QPushButton()  # Shows the rating; a click gives one more star.
        self.star.setObjectName("star")
        self.star.setToolTip("Un clic : une étoile de plus ; après trois, plus d'étoile")
        self.star.clicked.connect(self._star)
        buttons.addWidget(self.star)
        self.open_button = QPushButton("Ouvrir")
        self.open_button.setToolTip("Ouvrir avec l'application habituelle")
        self.open_button.clicked.connect(self._open)
        buttons.addWidget(self.open_button)
        self.trash = QPushButton("Corbeille")
        self.trash.setObjectName("slotTrash")
        self.trash.clicked.connect(self._trash)
        buttons.addWidget(self.trash)
        buttons.addStretch()
        layout.addLayout(buttons)

    def set_compact(self, compact: bool) -> None:
        """Four photos at once: smaller buttons, so the photos keep the room."""
        self.setProperty("compact", compact)
        for widget in (self.check, self.star, self.open_button, self.trash, self.caption):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self.check.setMinimumWidth(100 if compact else 140)

    def set_element(self, element: Element | None) -> None:
        self.element = element
        self.setVisible(element is not None)
        if element is not None:
            self.open_button.setVisible(not is_decodable(element.path))
        self.refresh()

    def refresh(self) -> None:
        element = self.element
        if element is None:
            return
        lib = self.viewer.controller.library
        recipe = lib.edits.get(element.path)
        caption = f"{element.name} · {short_date(element.date.date())}"
        checked = element.path in lib.selection
        self.check.setChecked(checked)
        self.check.setText("✓ Cochée" if checked else "Cocher")
        stars = lib.stars(element.path)
        self.star.setIcon(icons.make_icon(getattr(icons, f"stars_{stars}"), style.STAR, 28))
        self.star.setIconSize(QSize(28, 28))
        self.star.setAccessibleName(f"Note : {stars} étoile{'s' if stars > 1 else ''}" if stars
                                    else "Pas de note")
        if not is_decodable(element.path):
            kind = {Kind.VIDEO: "Vidéo"}.get(element.kind, "Fichier")
            self.photo.show_image(None, f"{kind} : {element.name}\n\n"
                                        "« Ouvrir » le montre avec l'application habituelle.")
            self.caption.setText(caption)
            return
        entry = self.viewer.loader.entry(element.path, recipe)
        if entry is None:
            # A new recipe: keep the photo shown until the new one is ready.
            if self.photo.image is None or self.shown_path != element.path:
                self.photo.show_image(None, "Chargement…")
        elif entry[0].isNull():
            self.photo.show_image(None, f"Cette photo ne peut pas être affichée :\n{element.name}")
        else:
            image, size = entry
            self.photo.show_image(image, edited=bool(recipe))
            if recipe and size is not None:
                caption += f" · retouchée : {dimensions(*size)} pixels"
        self.shown_path = element.path
        self.caption.setText(caption)

    def _toggle(self) -> None:
        if self.element is not None:
            self.viewer.controller.toggle(self.element.path)

    def _star(self) -> None:
        if self.element is not None:
            path = self.element.path
            lib = self.viewer.controller.library
            self.viewer.controller.set_stars([path], (lib.stars(path) + 1) % (STARS + 1))

    def _trash(self) -> None:
        if self.element is not None:
            self.viewer.trash(self.element.path)

    def _open(self) -> None:
        if self.element is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.element.path)))


# -- the window --------------------------------------------------------------


class BigView(QDialog):
    def __init__(self, controller, paths: list[Path], start: Path | None, title: str,
                 parent=None, per_page: int | None = None) -> None:
        """``per_page``: imposed (1 from a thumbnail), else the last one chosen."""
        super().__init__(parent)
        self.setObjectName("bigView")
        self.setWindowTitle("Photothèque — vue en grand")
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.controller = controller
        self.order = list(paths)
        self.loader = ImageLoader(self)
        self.loader.ready.connect(self._image_ready)
        self.settings = QSettings()
        self.per_page = per_page or int(self.settings.value("viewer/per_page", 2))
        if self.per_page not in (1, 2, 4):
            self.per_page = 2
        self.first = start if start is not None else (self.order[0] if self.order else None)
        self.current_slot = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        name = QLabel(title)
        name.setObjectName("muted")
        titles.addWidget(name)
        self.position = QLabel()
        font = self.position.font()
        font.setBold(True)
        self.position.setFont(font)
        titles.addWidget(self.position)
        top.addLayout(titles, 1)
        top.addWidget(QLabel("Afficher"))
        self.count_group = QButtonGroup(self)
        for n in (1, 2, 4):
            button = QPushButton(str(n))
            button.setCheckable(True)
            button.setChecked(n == self.per_page)
            button.setMinimumWidth(48)
            button.setToolTip(f"{plural(n, 'photo')} à la fois")
            button.clicked.connect(lambda _=False, n=n: self.set_per_page(n))
            self.count_group.addButton(button, n)
            top.addWidget(button)
        top.addSpacing(20)
        # Panels on demand, one at a time; a second click closes it.
        self.panel_buttons: dict[str, QPushButton] = {}
        for key, text, tip in (("info", "Infos", "Afficher ou masquer les informations de la photo"),
                               ("edit", "Retoucher", "Afficher ou masquer la retouche")):
            button = QPushButton(text)
            button.setCheckable(True)
            button.setMinimumWidth(110)
            button.setToolTip(tip)
            button.clicked.connect(lambda checked, key=key: self.show_panel(key if checked else ""))
            self.panel_buttons[key] = button
            top.addWidget(button)
        top.addSpacing(20)
        self.undo_button = QPushButton("Annuler")
        self.undo_button.clicked.connect(controller.undo_stack.undo)
        controller.undo_stack.canUndoChanged.connect(self.undo_button.setEnabled)
        controller.undo_stack.undoTextChanged.connect(self._undo_text)
        self.undo_button.setEnabled(controller.undo_stack.canUndo())
        top.addWidget(self.undo_button)
        close = QPushButton("Fermer")
        close.setMinimumWidth(110)
        close.clicked.connect(self.accept)
        top.addWidget(close)
        layout.addLayout(top)

        middle = QHBoxLayout()
        middle.setSpacing(14)
        self.previous = QPushButton("‹")
        self.previous.setObjectName("arrow")
        self.previous.setToolTip("Photos précédentes")
        self.previous.setAccessibleName("Photos précédentes")
        self.previous.clicked.connect(lambda: self.move_page(-1))
        middle.addWidget(self.previous)
        self.slots_box = QWidget()
        self.slots_layout = QGridLayout(self.slots_box)
        self.slots_layout.setContentsMargins(0, 0, 0, 0)
        self.slots_layout.setSpacing(16)
        middle.addWidget(self.slots_box, 1)
        self.next = QPushButton("›")
        self.next.setObjectName("arrow")
        self.next.setToolTip("Photos suivantes")
        self.next.setAccessibleName("Photos suivantes")
        self.next.clicked.connect(lambda: self.move_page(1))
        middle.addWidget(self.next)
        self.info_panel = InfoPanel(self)
        self.edit_panel = EditPanel(self)
        for panel in (self.info_panel, self.edit_panel):
            panel.hide()
            middle.addWidget(panel)
        layout.addLayout(middle, 1)

        bottom = QHBoxLayout()
        hint = QLabel("Clavier, en option : ← → changer de photos · Espace cocher · "
                      "Suppr corbeille · I infos · Ctrl-Z annuler")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        bottom.addWidget(hint, 1)
        self.summary = QLabel()
        bottom.addWidget(self.summary)
        layout.addLayout(bottom)

        self.slots = [Slot(self) for _ in range(4)]
        for slot in self.slots:
            slot.setParent(self.slots_box)
            slot.chosen.connect(self._choose)
        # Keys go to the window (Space checks, arrows move), not to a button.
        for button in self.findChildren(QPushButton):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        controller.selection_changed.connect(self._refresh_slots)
        controller.marks_changed.connect(self._refresh_slots)
        controller.content_changed.connect(self.update_page)
        controller.edits_changed.connect(self._edits_changed)
        self.finished.connect(self._disconnect)
        self._infos: dict[Path, FileInfo | None] = {}
        self.panel = ""
        self._place_slots()
        self.update_page()
        self.show_panel(str(self.settings.value("viewer/panel", "")))

    # -- content ------------------------------------------------------------

    def visible(self) -> list[Path]:
        """The list as it stands: photos still in place (a trash undone brings one back)."""
        lib = self.controller.library
        return [p for p in self.order if lib.get(p) is not None]

    def _start(self, visible: list[Path]) -> int:
        if self.first in visible:
            start = visible.index(self.first)
        elif self.first in self.order:
            # The first one left: take the next one still there.
            later = set(self.order[self.order.index(self.first):])
            start = next((i for i, p in enumerate(visible) if p in later), len(visible))
        else:
            start = 0
        return max(0, min(start, len(visible) - 1))

    def shown(self) -> list[Path]:
        visible = self.visible()
        start = self._start(visible)
        return visible[start:start + self.per_page]

    def update_page(self) -> None:
        lib = self.controller.library
        visible = self.visible()
        if not visible:
            self.position.setText("Il n'y a plus de photo à afficher ici.")
            for slot in self.slots:
                slot.set_element(None)
            self.previous.setEnabled(False)
            self.next.setEnabled(False)
            self._update_summary()
            if hasattr(self, "panel"):
                self._update_panel()
            return
        start = self._start(visible)
        self.first = visible[start]
        shown = visible[start:start + self.per_page]
        for i, slot in enumerate(self.slots):
            slot.set_element(lib.get(shown[i]) if i < len(shown) and i < self.per_page else None)
        self.current_slot = min(self.current_slot, len(shown) - 1)
        self._mark_current()
        first, last = start + 1, start + len(shown)
        total = number(len(visible))
        if len(shown) == 1:
            text = f"Photo {number(first)} sur {total}"
        elif len(shown) == 2:
            text = f"Photos {number(first)} et {number(last)} sur {total}"
        else:
            text = f"Photos {number(first)} à {number(last)} sur {total}"
        days = sorted({lib.get(p).date.date() for p in shown})
        if len(days) == 1:
            text += f" · {short_date(days[0])}"
        self.position.setText(text)
        self.previous.setEnabled(start > 0)
        self.next.setEnabled(start + self.per_page < len(visible))
        self._update_summary()
        # Read the next page ahead.
        for path in visible[start + self.per_page:start + 2 * self.per_page]:
            if is_decodable(path):
                self.loader.image(path, lib.edits.get(path))

    def _refresh_slots(self) -> None:
        for slot in self.slots:
            slot.refresh()
        self._update_summary()
        if self.panel == "edit":
            self.edit_panel.refresh()  # « Les n photos cochées ».

    def _edits_changed(self) -> None:
        for slot in self.slots:
            slot.refresh()
        self._update_panel()

    # -- panels ---------------------------------------------------------------

    def info(self, path: Path) -> FileInfo | None:
        """What the file says about itself, read once (headers only)."""
        if path not in self._infos:
            try:
                self._infos[path] = read_info(path)
            except OSError:
                self._infos[path] = None
        return self._infos[path]

    def show_panel(self, key: str) -> None:
        """« info », « edit », or "" for none."""
        if key not in self.panel_buttons:
            key = ""
        self.panel = key
        self.settings.setValue("viewer/panel", key)
        for name, button in self.panel_buttons.items():
            button.setChecked(name == key)
        self.info_panel.setVisible(key == "info")
        self.edit_panel.setVisible(key == "edit")
        self._update_panel()

    def _update_panel(self) -> None:
        slot = self._current()
        element = slot.element if slot is not None else None
        if self.panel == "info":
            self.info_panel.show_element(element)
        elif self.panel == "edit":
            self.edit_panel.show_element(element)

    def _update_summary(self) -> None:
        checked = len(self.controller.library.selection)
        self.summary.setText(f"{plural(checked, 'photo')} {'cochées' if checked > 1 else 'cochée'}")

    def _image_ready(self, path: Path) -> None:
        for slot in self.slots:
            if slot.element is not None and slot.element.path == path:
                slot.refresh()

    # -- layout -------------------------------------------------------------

    def _place_slots(self) -> None:
        for slot in self.slots:
            self.slots_layout.removeWidget(slot)
            slot.hide()
        columns = 1 if self.per_page == 1 else 2
        rows = (self.per_page + columns - 1) // columns
        for i in range(self.per_page):
            self.slots_layout.addWidget(self.slots[i], i // columns, i % columns)
        # An empty row or column must take no room: the photos get all of it.
        for i in range(2):
            self.slots_layout.setRowStretch(i, 1 if i < rows else 0)
            self.slots_layout.setColumnStretch(i, 1 if i < columns else 0)
        compact = self.per_page == 4
        for slot in self.slots:
            slot.set_compact(compact)

    def set_per_page(self, n: int) -> None:
        self.per_page = n
        self.count_group.button(n).setChecked(True)
        self.settings.setValue("viewer/per_page", n)
        self._place_slots()
        self.update_page()

    # -- navigation and verbs -------------------------------------------------

    def move_page(self, step: int) -> None:
        visible = self.visible()
        if not visible:
            return
        start = self._start(visible) + step * self.per_page
        start = max(0, min(start, len(visible) - 1))
        self.first = visible[start]
        self.current_slot = 0 if step > 0 else min(self.per_page, len(visible) - start) - 1
        self.update_page()

    def trash(self, path: Path) -> None:
        visible = self.visible()
        if path == self.first and path in visible:
            # Keep the page where it is: the next photo slides in.
            i = visible.index(path)
            following = visible[i + 1:] or visible[:i][-1:]
            self.first = following[0] if following else None
        result = self.controller.trash([path])
        if result.failed:
            QMessageBox.warning(self, "Corbeille",
                                "Ce fichier n'a pas pu être mis à la corbeille :\n"
                                + "\n".join(f"{p.name} : {why}" for p, why in result.failed))

    def _choose(self, slot: Slot) -> None:
        self.current_slot = self.slots.index(slot)
        self._mark_current()

    def _mark_current(self) -> None:
        many = self.per_page > 1
        for i, slot in enumerate(self.slots):
            slot.photo.current = many and i == self.current_slot
            slot.photo.update()
        if hasattr(self, "panel"):  # Not while the window is being built.
            self._update_panel()

    def _current(self) -> Slot | None:
        slot = self.slots[self.current_slot] if 0 <= self.current_slot < 4 else None
        return slot if slot is not None and slot.element is not None else None

    def keyPressEvent(self, event) -> None:
        key = event.key()
        slot = self._current()
        if key == Qt.Key.Key_Left:
            if self.per_page > 1 and self.current_slot > 0:
                self.current_slot -= 1
                self._mark_current()
            else:
                self.move_page(-1)
        elif key == Qt.Key.Key_Right:
            shown = len(self.shown())
            if self.per_page > 1 and self.current_slot < shown - 1:
                self.current_slot += 1
                self._mark_current()
            else:
                self.move_page(1)
        elif key == Qt.Key.Key_Space and slot is not None:
            slot._toggle()
        elif key == Qt.Key.Key_Delete and slot is not None:
            slot._trash()
        elif key == Qt.Key.Key_I:
            self.show_panel("" if self.panel == "info" else "info")
        else:
            super().keyPressEvent(event)

    def _undo_text(self, text: str) -> None:
        self.undo_button.setToolTip(f"Annuler : {text}" if text else "")

    def _disconnect(self) -> None:
        self.loader.stop()
        for signal, slot in ((self.controller.undo_stack.canUndoChanged, self.undo_button.setEnabled),
                             (self.controller.undo_stack.undoTextChanged, self._undo_text),
                             (self.controller.selection_changed, self._refresh_slots),
                             (self.controller.marks_changed, self._refresh_slots),
                             (self.controller.content_changed, self.update_page),
                             (self.controller.edits_changed, self._edits_changed)):
            signal.disconnect(slot)
