"""The contact sheet: thumbnails grouped by day, in justified rows.

A virtualised model-view: Qt only asks for what is visible, and thumbnails
are requested at paint time. Day headers are rows as wide as the view, so
each day starts on a new line. The first display of core/displays.py: rows
of equal height, each tile as wide as its photo's proportions ask (read with
the dates), each row stretched to the full width but the last one of a day;
the whole photo, never cropped (docs/05, A13).

- The round mark (top right) checks or unchecks, with one click.
- For the advanced user, the gestures of a file manager (Windows Explorer),
  except that nothing ever clears the other checks, since they are kept from
  view to view:
  - a click or an arrow moves the current photo and sets the anchor;
  - Ctrl-click, Space or Ctrl-Space check or uncheck one photo, and set the anchor;
  - Shift-click and Shift + arrows check the range from the anchor; the range
    follows the cursor, so going back unchecks what the gesture had checked.
    When the anchor was just unchecked, the range is unchecked instead;
  - Ctrl + arrows move without touching the anchor; Ctrl-A checks the whole view.
- The current photo shows a translucent bar with ITS own verbs:
  ★, trash, see large, « … ». They act on this photo only.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path

from PySide6.QtCore import (
    QAbstractListModel, QEvent, QModelIndex, QPoint, QRect, QRectF, QSize, Qt, Signal,
)
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractItemView, QListView, QStyledItemDelegate, QToolTip

from photospaces.core import Element, Kind
from photospaces.core.attributes import Group, by_day
from photospaces.core.displays import justify, tile_proportions
from photospaces.core.elements import is_decodable

from . import icons, style
from .text import plural

TILE = 176  # Height of a row of photos; a square card for a file without a preview.
SPACING = 12
HEADER_HEIGHT = 56
MARK = 28
BAR_HEIGHT = 42
BAR_BUTTON = 36  # Width of a button of the bar at most: its own square, not a share of the bar.
BAR_GAP = 24  # At least this much free between the trash and the other buttons.

ROW_ROLE = Qt.ItemDataRole.UserRole + 1


@dataclass(slots=True)
class Row:
    group: Group  # By default, a day (core/attributes.Group).
    element: Element | None = None  # None: the group's header.

    @property
    def day_elements(self) -> list[Element]:
        return self.group.elements

    @property
    def is_header(self) -> bool:
        return self.element is None


class GridModel(QAbstractListModel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.rows: list[Row] = []
        self._row_of: dict[Path, int] = {}
        self.sizes: list[QSize] = []  # Of each row: tiles justified, headers unused.
        self.width = 0  # What a row of tiles may fill (set by the view).
        # Each day's tile proportions (header row, proportions), made with the
        # rows: a resize only lays the rows out again.
        self._days: list[tuple[int, list[float]]] = []

    def set_elements(self, elements: list[Element]) -> None:
        self.beginResetModel()
        self.rows = []
        for group in by_day().groups(elements):
            self.rows.append(Row(group))
            self.rows.extend(Row(group, element) for element in group.elements)
        self._row_of = {r.element.path: i for i, r in enumerate(self.rows) if r.element}
        self._days = [(i, [tile_proportions(e) for e in r.day_elements])
                      for i, r in enumerate(self.rows) if r.is_header]
        self._justify()
        self.endResetModel()

    def set_width(self, width: int) -> bool:
        """The view's room for a row changed; True if the tiles must move."""
        if width == self.width:
            return False
        self.width = width
        self._justify()
        return True

    def _justify(self) -> None:
        """Each day's tiles in justified rows (core.displays.justify)."""
        self.sizes = [QSize(TILE, TILE)] * len(self.rows)
        if self.width <= 0:
            return
        for header, proportions in self._days:
            tiles = justify(proportions, self.width, TILE, SPACING)
            self.sizes[header + 1:header + 1 + len(tiles)] = [QSize(w, h) for w, h in tiles]

    def elements(self) -> list[Element]:
        return [r.element for r in self.rows if r.element is not None]

    def index_of(self, path: Path) -> QModelIndex:
        row = self._row_of.get(path)
        return self.index(row) if row is not None else QModelIndex()

    def path_changed(self, path: Path) -> None:
        index = self.index_of(path)
        if index.isValid():
            self.dataChanged.emit(index, index)

    def repaint_all(self) -> None:
        if self.rows:
            self.dataChanged.emit(self.index(0), self.index(len(self.rows) - 1))

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        if role == ROW_ROLE:
            return row
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return row.group.title if row.is_header else row.element.name
        return None

    def flags(self, index: QModelIndex):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        if self.rows[index.row()].is_header:
            return Qt.ItemFlag.ItemIsEnabled  # Clickable (« Tout cocher »), never current.
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable


class Button(Enum):
    MARK = auto()
    DAY = auto()
    STAR = auto()
    TRASH = auto()
    LARGE = auto()
    MORE = auto()
    RESTORE = auto()


TOOLTIPS = {
    Button.MARK: "Cocher ou décocher",
    Button.STAR: "Préférée",
    Button.TRASH: "Mettre à la corbeille",
    Button.LARGE: "Voir en grand",
    Button.MORE: "Autres actions sur cette photo",
    Button.RESTORE: "Remettre à sa place",
}


class GridDelegate(QStyledItemDelegate):
    def __init__(self, view: GridView) -> None:
        super().__init__(view)
        self.view = view

    # -- geometry -----------------------------------------------------------

    def sizeHint(self, option, index) -> QSize:
        row: Row = index.data(ROW_ROLE)
        if row is not None and row.is_header:
            return QSize(self.view.header_width(), HEADER_HEIGHT)
        model = index.model()
        if isinstance(model, GridModel) and index.row() < len(model.sizes):
            return model.sizes[index.row()]
        return QSize(TILE, TILE)

    def photo_rect(self, rect: QRect, element: Element) -> QRect:
        """Where the whole photo is drawn in its tile; the tile itself until the
        thumbnail is ready. The mark and the bar sit on the photo."""
        pixmap = self.view.loader.peek(element.path) if is_decodable(element.path) else None
        if pixmap is None or pixmap.isNull():
            return QRect(rect)
        size = pixmap.size().scaled(rect.size(), Qt.AspectRatioMode.KeepAspectRatio)
        photo = QRect(0, 0, size.width(), size.height())
        photo.moveCenter(rect.center())
        return photo

    @staticmethod
    def mark_rect(rect: QRect) -> QRect:
        return QRect(rect.right() - MARK - 8, rect.top() + 8, MARK, MARK)

    @staticmethod
    def day_button_rect(rect: QRect) -> QRect:
        return QRect(rect.right() - 150, rect.top() + 10, 140, HEADER_HEIGHT - 20)

    def bar_rect(self, rect: QRect) -> QRect:
        return QRect(rect.left(), rect.bottom() - BAR_HEIGHT + 1, rect.width(), BAR_HEIGHT)

    def bar_buttons(self, rect: QRect) -> list[tuple[Button, QRect]]:
        """The trash alone on the left, the other verbs on the right: the
        middle of the bar is still the photo, so a click meant for the photo
        does not throw it away. Each button takes only its own square."""
        bar = self.bar_rect(rect)
        left, right = (
            ([Button.RESTORE], [Button.LARGE]) if self.view.trash_mode
            else ([Button.TRASH], [Button.STAR, Button.LARGE, Button.MORE])
        )
        count = len(left) + len(right)
        side = min(BAR_BUTTON, (bar.width() - BAR_GAP - 4) // count)
        if side < 22:  # Too narrow for a gap: side by side.
            side = bar.width() // count
            kinds = left + right
            return [(k, QRect(bar.left() + i * side, bar.top(), side, bar.height()))
                    for i, k in enumerate(kinds)]
        found = [(k, QRect(bar.left() + 2 + i * side, bar.top(), side, bar.height()))
                 for i, k in enumerate(left)]
        start = bar.right() - 1 - len(right) * side
        found += [(k, QRect(start + i * side, bar.top(), side, bar.height()))
                  for i, k in enumerate(right)]
        return found

    def hit(self, index: QModelIndex, rect: QRect, pos: QPoint) -> Button | None:
        row: Row = index.data(ROW_ROLE)
        if row is None:
            return None
        if row.is_header:
            return Button.DAY if self.day_button_rect(rect).contains(pos) else None
        photo = self.photo_rect(rect, row.element)
        if not self.view.trash_mode and self.mark_rect(photo).adjusted(-6, -6, 6, 6).contains(pos):
            return Button.MARK
        if index == self.view.currentIndex():
            for kind, area in self.bar_buttons(photo):
                if area.contains(pos):
                    return kind
        return None

    # -- painting -----------------------------------------------------------

    def paint(self, painter: QPainter, option, index) -> None:
        row: Row = index.data(ROW_ROLE)
        if row is None:
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if row.is_header:
            self._paint_header(painter, option.rect, row)
        else:
            self._paint_tile(painter, option.rect, row.element, index == self.view.currentIndex())
        painter.restore()

    def _paint_header(self, painter: QPainter, rect: QRect, row: Row) -> None:
        card = QRectF(rect).adjusted(0, 4, 0, -4)
        painter.setPen(QPen(QColor(style.BORDER), 1))
        painter.setBrush(QColor(style.PANEL))
        painter.drawRoundedRect(card, 10, 10)

        font = QFont(painter.font())
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(style.TEXT))
        title = row.group.title
        text_rect = card.adjusted(16, 0, 0, 0)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, title)
        title_width = painter.fontMetrics().horizontalAdvance(title)

        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(style.MUTED))
        painter.drawText(text_rect.adjusted(title_width + 14, 0, 0, 0),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         plural(len(row.day_elements), "photo"))

        if not self.view.trash_mode:
            selection = self.view.selection()
            all_checked = all(e.path in selection for e in row.day_elements)
            button = QRectF(self.day_button_rect(rect))
            painter.setPen(QPen(QColor(style.BORDER_STRONG), 1))
            painter.setBrush(QColor(style.PANEL))
            painter.drawRoundedRect(button, 8, 8)
            painter.setPen(QColor(style.TEXT))
            painter.drawText(button, Qt.AlignmentFlag.AlignCenter,
                             "Tout décocher" if all_checked else "Tout cocher")

    def _paint_tile(self, painter: QPainter, rect: QRect, element: Element, current: bool) -> None:
        pixmap = self.view.loader.pixmap(element.path) if is_decodable(element.path) else None
        loaded = pixmap is not None and not pixmap.isNull()
        # The whole photo, as in Picasa: for sorting, nothing must be cropped.
        # It lies on the page itself, without grey bands around it.
        photo = QRectF(self.photo_rect(rect, element))
        clip = QPainterPath()
        clip.addRoundedRect(photo, 6, 6)
        if loaded:
            painter.save()
            painter.setClipPath(clip)
            painter.drawPixmap(photo, pixmap, QRectF(pixmap.rect()))
            painter.restore()
        else:
            painter.fillPath(clip, QColor(style.TILE))  # Waiting, or not an image.
            if not is_decodable(element.path) or self.view.loader.is_failed(element.path):
                self._paint_file_card(painter, photo, element)

        if self.view.is_favorite(element.path):
            pill = QRectF(photo.left() + 6, photo.bottom() - 32, 30, 26)
            if current:
                pill.moveTop(photo.top() + 6)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(20, 20, 20, 184))
            painter.drawRoundedRect(pill, 6, 6)
            icons.star(painter, pill.adjusted(7, 5, -7, -5), QColor(style.STAR))

        checked = element.path in self.view.selection()
        if checked and not self.view.trash_mode:
            # Seen from afar: a checked photo is framed, not only marked.
            painter.setPen(QPen(QColor(style.ACCENT), 4))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(photo.adjusted(2, 2, -2, -2), 5, 5)
        if current:
            painter.setPen(QPen(QColor(style.TEXT), 2, Qt.PenStyle.SolidLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(photo.adjusted(1, 1, -1, -1), 6, 6)  # Inside: no trace left.
            self._paint_bar(painter, photo.toRect(), element)

        if not self.view.trash_mode:
            self._paint_mark(painter, QRectF(self.mark_rect(photo.toRect())), checked)

    def _paint_file_card(self, painter: QPainter, tile: QRectF, element: Element) -> None:
        painter.setPen(QColor(style.MUTED))
        font = QFont(painter.font())
        if element.kind is Kind.VIDEO:
            label = "▶"
            font.setPixelSize(40)
        else:
            label = element.path.suffix.upper().lstrip(".") or "?"
            font.setPixelSize(26)
            font.setBold(True)
        painter.save()
        painter.setFont(font)
        painter.drawText(tile.adjusted(0, 0, 0, -36), Qt.AlignmentFlag.AlignCenter, label)
        painter.restore()
        name_rect = tile.adjusted(10, tile.height() - 40, -10, -8)
        name = painter.fontMetrics().elidedText(element.name, Qt.TextElideMode.ElideMiddle,
                                                int(name_rect.width()))
        painter.setPen(QColor(style.TEXT))
        painter.drawText(name_rect, Qt.AlignmentFlag.AlignCenter, name)

    def _paint_mark(self, painter: QPainter, rect: QRectF, checked: bool) -> None:
        if checked:
            painter.setPen(QPen(QColor("white"), 2))
            painter.setBrush(QColor(style.ACCENT))
            painter.drawEllipse(rect.adjusted(1, 1, -1, -1))
            icons.check(painter, rect.adjusted(5, 5, -5, -5), QColor("white"))
        else:
            painter.setPen(QPen(QColor(0, 0, 0, 90), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(rect)
            painter.setPen(QPen(QColor("white"), 2))
            painter.setBrush(QColor(255, 255, 255, 140))
            painter.drawEllipse(rect.adjusted(1, 1, -1, -1))

    def _paint_bar(self, painter: QPainter, rect: QRect, element: Element) -> None:
        buttons = self.bar_buttons(rect)
        bar = QRectF(self.bar_rect(rect))
        path = QPainterPath()
        path.addRoundedRect(bar, 8, 8)
        path.addRect(bar.adjusted(0, 0, 0, -10))  # Square top corners.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(20, 20, 20, 170))
        painter.drawPath(path.simplified())
        white = QColor("white")
        for kind, area in buttons:
            icon = QRectF(area).adjusted(0, 0, 0, 0)
            side = 20
            icon = QRectF(icon.center().x() - side / 2, icon.center().y() - side / 2, side, side)
            if kind is Button.STAR:
                icons.star(painter, icon, QColor(style.STAR), self.view.is_favorite(element.path))
            elif kind is Button.TRASH:
                icons.trash(painter, icon, white)
            elif kind is Button.LARGE:
                icons.expand(painter, icon, white)
            elif kind is Button.MORE:
                icons.dots(painter, icon, white)
            elif kind is Button.RESTORE:
                icons.restore_arrow(painter, icon, white)

    # -- events -------------------------------------------------------------

    def editorEvent(self, event, model, option, index) -> bool:
        if (event.type() == QEvent.Type.MouseButtonRelease
                and event.button() == Qt.MouseButton.LeftButton):
            button = self.hit(index, option.rect, event.position().toPoint())
            if button is Button.MARK or button is Button.DAY:
                self.view.button_clicked(button, index)
                return True
            if button is not None and self.view.was_current_on_press(index):
                self.view.button_clicked(button, index)
                return True
        return False

    def helpEvent(self, event, view, option, index) -> bool:
        button = self.hit(index, option.rect, event.pos())
        if button in TOOLTIPS:
            QToolTip.showText(event.globalPos(), TOOLTIPS[button], view)
            return True
        QToolTip.hideText()
        return True


class GridView(QListView):
    """Signals carry element paths."""

    open_large = Signal(object)
    trash_one = Signal(object)
    favorite_one = Signal(object)
    restore_one = Signal(object)
    more = Signal(object, QPoint)
    toggle_one = Signal(object)
    # The whole selection to apply, its undo text, and a gesture: steps with
    # the same gesture are undone together.
    apply_selection = Signal(object, str, object)
    day_clicked = Signal(object)  # Row of the header.

    def __init__(self, loader, selection_getter, is_favorite, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("grid")
        self.loader = loader
        self.selection = selection_getter
        self.is_favorite = is_favorite  # path → bool, asked when a tile is painted.
        self.trash_mode = False
        self._current_on_press = QModelIndex()
        self._swallow_release = False
        self._gesture = 0
        self._sweeping = False
        self.set_anchor(None)

        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setSpacing(SPACING)  # Between tiles and rows, as in the mockup.
        self.setUniformItemSizes(False)
        self.setLayoutMode(QListView.LayoutMode.Batched)
        self.setBatchSize(500)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.verticalScrollBar().setSingleStep(48)
        self.setItemDelegate(GridDelegate(self))
        loader.ready.connect(self._thumbnail_ready)

    def header_width(self) -> int:
        return max(TILE, self.row_width())

    def row_width(self) -> int:
        """What a row may fill: Qt's flow starts one spacing in, puts one
        spacing between items, and wraps an item that would end closer than
        one spacing (+1 px) from the right edge (measured)."""
        return self.viewport().width() - 2 * self.spacing() - 2

    def setModel(self, model) -> None:
        super().setModel(model)
        if isinstance(model, GridModel):
            model.set_width(self.row_width())

    def element_at(self, index: QModelIndex) -> Element | None:
        row: Row | None = index.data(ROW_ROLE) if index.isValid() else None
        return row.element if row else None

    def current_element(self) -> Element | None:
        return self.element_at(self.currentIndex())

    def was_current_on_press(self, index: QModelIndex) -> bool:
        return index == self._current_on_press

    def button_clicked(self, button: Button, index: QModelIndex) -> None:
        row: Row = index.data(ROW_ROLE)
        if button is Button.DAY:
            self.day_clicked.emit(row)
            return
        path = row.element.path
        if button is Button.MARK:
            self._toggle(path)
        elif button is Button.STAR:
            self.favorite_one.emit(path)
        elif button is Button.TRASH:
            self.trash_one.emit(path)
        elif button is Button.LARGE:
            self.open_large.emit(path)
        elif button is Button.RESTORE:
            self.restore_one.emit(path)
        elif button is Button.MORE:
            rect = self.visualRect(index)
            self.more.emit(path, self.viewport().mapToGlobal(rect.bottomRight()))

    def _thumbnail_ready(self, path: Path) -> None:
        model = self.model()
        if isinstance(model, GridModel):
            model.path_changed(path)

    # -- Qt overrides -------------------------------------------------------

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        model = self.model()
        if isinstance(model, GridModel):
            model.set_width(self.row_width())  # The rows are justified again.
        self.scheduleDelayedItemsLayout()  # Day headers follow the width.

    def currentChanged(self, current: QModelIndex, previous: QModelIndex) -> None:
        super().currentChanged(current, previous)
        row = current.data(ROW_ROLE) if current.isValid() else None
        if row is not None and row.is_header:
            # A day header is never the current photo: keep the previous one.
            self.selectionModel().setCurrentIndex(
                previous, self.selectionModel().SelectionFlag.NoUpdate)

    def moveCursor(self, action, modifiers) -> QModelIndex:
        """Day headers are skipped: the arrows go from one photo to the next."""
        index = super().moveCursor(action, modifiers)
        model = self.model()
        if not index.isValid() or not isinstance(model, GridModel):
            return index
        Action = QAbstractItemView.CursorAction
        forward = action in (Action.MoveRight, Action.MoveNext, Action.MoveDown,
                             Action.MovePageDown, Action.MoveHome)
        row = index.row()
        while 0 <= row < len(model.rows) and model.rows[row].is_header:
            row += 1 if forward else -1
        if not 0 <= row < len(model.rows):
            return self.currentIndex()
        return model.index(row)

    # -- checking, file manager style -----------------------------------------

    def set_anchor(self, path: Path | None, checks: bool = True) -> None:
        """Where the next range starts, and whether it checks or unchecks."""
        self._anchor = path
        self._anchor_checks = checks
        self._base: frozenset[Path] | None = None  # The checks before the range.
        self._after: frozenset[Path] | None = None  # The checks the range left.

    def _toggle(self, path: Path) -> None:
        self.toggle_one.emit(path)
        self.set_anchor(path, path in self.selection())

    def _rows_between(self, first: int, last: int) -> list[Path]:
        model = self.model()
        low, high = sorted((first, last))
        return [r.element.path for r in model.rows[low:high + 1] if r.element is not None]

    def _apply_range(self, target: QModelIndex, gesture) -> None:
        """Checks = those before the range, plus (or minus) anchor..target."""
        model = self.model()
        anchor = model.index_of(self._anchor) if self._anchor is not None else QModelIndex()
        if not anchor.isValid():
            self.set_anchor(self.element_at(target).path)
            anchor = target
        now = self.selection().snapshot()
        if self._base is None or now != self._after:
            self._base = now  # Something else changed the checks: start from them.
        paths = frozenset(self._rows_between(anchor.row(), target.row()))
        if self._anchor_checks:
            after, text = self._base | paths, "Cocher plusieurs photos"
        else:
            after, text = self._base - paths, "Décocher plusieurs photos"
        self._after = after
        self.apply_selection.emit(after, text, gesture)

    def mousePressEvent(self, event) -> None:
        self._current_on_press = self.currentIndex()
        self._swallow_release = False
        index = self.indexAt(event.position().toPoint())
        element = self.element_at(index)
        modifiers = event.modifiers()
        Mod = Qt.KeyboardModifier
        if element is None or self.trash_mode or event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        if modifiers & (Mod.ControlModifier | Mod.ShiftModifier):
            self._swallow_release = True  # The mark must not toggle a second time.
            self.setCurrentIndex(index)
            if modifiers & Mod.ShiftModifier:
                self._apply_range(index, None)
            else:
                self._toggle(element.path)
            return
        self.set_anchor(element.path)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._swallow_release:
            self._swallow_release = False
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        element = self.element_at(self.indexAt(event.position().toPoint()))
        if element is not None:
            self.open_large.emit(element.path)
            return
        super().mouseDoubleClickEvent(event)

    MOVE_KEYS = {
        Qt.Key.Key_Left: QAbstractItemView.CursorAction.MoveLeft,
        Qt.Key.Key_Right: QAbstractItemView.CursorAction.MoveRight,
        Qt.Key.Key_Up: QAbstractItemView.CursorAction.MoveUp,
        Qt.Key.Key_Down: QAbstractItemView.CursorAction.MoveDown,
        Qt.Key.Key_PageUp: QAbstractItemView.CursorAction.MovePageUp,
        Qt.Key.Key_PageDown: QAbstractItemView.CursorAction.MovePageDown,
        Qt.Key.Key_Home: QAbstractItemView.CursorAction.MoveHome,
        Qt.Key.Key_End: QAbstractItemView.CursorAction.MoveEnd,
    }

    def keyPressEvent(self, event) -> None:
        element = self.current_element()
        key = event.key()
        Mod = Qt.KeyboardModifier
        shift = bool(event.modifiers() & Mod.ShiftModifier)
        ctrl = bool(event.modifiers() & Mod.ControlModifier)
        if key in self.MOVE_KEYS:
            new = self.moveCursor(self.MOVE_KEYS[key], event.modifiers())
            if not new.isValid() or self.element_at(new) is None:
                return
            self.setCurrentIndex(new)
            self.scrollTo(new)
            if shift and not self.trash_mode:
                if not self._sweeping:
                    self._sweeping = True
                    self._gesture += 1
                self._apply_range(new, ("sweep", self._gesture))
            elif not ctrl:
                self.set_anchor(self.element_at(new).path)
            return
        if self.trash_mode:
            if element is not None and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.open_large.emit(element.path)
                return
            super().keyPressEvent(event)
            return
        if event.matches(QKeySequence.StandardKey.SelectAll):
            model = self.model()
            paths = frozenset(e.path for e in model.elements())
            self.apply_selection.emit(self.selection().snapshot() | paths, "Tout cocher", None)
            return
        if element is not None:
            if key == Qt.Key.Key_Space:
                self._toggle(element.path)
                return
            if key == Qt.Key.Key_Delete:
                self.trash_one.emit(element.path)
                return
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.open_large.emit(element.path)
                return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Shift:
            self._sweeping = False  # The next Shift + arrows is a new undo step.
        super().keyReleaseEvent(event)
