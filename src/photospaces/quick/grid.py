"""The grid of the QML page: justified rows grouped by day, and its gestures.

QML draws and passes on clicks and keys; everything that decides lives here,
testable without QML. The gestures are those of `ui/grid.py` (CLAUDE.md,
« Comportements d'interface »):

- the round mark checks or unchecks, with one click;
- a click or an arrow moves the current photo and sets the anchor;
- Ctrl-click, Space or Ctrl-Space check or uncheck one photo and set the anchor;
- Shift-click and Shift + arrows check the range from the anchor; the range
  follows the cursor, going back gives back what the gesture had checked; if
  the anchor was just unchecked, the range unchecks; one undo step per
  Shift + arrows gesture;
- Ctrl + arrows move without touching the anchor; Ctrl-A checks the whole view;
- the arrows go from one day to the next; up and down go to the nearest
  photo of the row above or below.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt, Signal, Slot

from photospaces.core import previews
from photospaces.core.displays import justify, tile_proportions
from photospaces.core.elements import Element
from photospaces.core.attributes import Group, by_day
from photospaces.ui.text import plural

ROW_HEIGHT = 180  # Height of a row of photos, by default (the « Affichage » slider).
MIN_ROW_HEIGHT, MAX_ROW_HEIGHT = 100, 400
GRID_STEP = 20  # One notch of the slider, the wheel or Ctrl +.
GAP = 12  # Between tiles and between rows, as in the mockup.
HEADER_HEIGHT = 64  # A day's card, and the gap under it, for 16 px text.
PAGE_ROWS = 3  # Page up / page down.

SHIFT = Qt.KeyboardModifier.ShiftModifier.value
CTRL = Qt.KeyboardModifier.ControlModifier.value
K = Qt.Key


@dataclass
class Row:
    kind: str  # « day » or « tiles »
    day: int  # Index in GridModel.days
    tiles: list[tuple[int, int, int]] = field(default_factory=list)  # (element, width, height)
    header: int = HEADER_HEIGHT  # A day's card follows the text's size.

    @property
    def height(self) -> int:
        return self.header if self.kind == "day" else self.tiles[0][2] + GAP


@dataclass
class Day:
    """A group of the view (core/attributes.Group): by default, a day."""

    group: Group
    first: int  # Elements first..last-1
    last: int
    proportions: list[float]

    @property
    def title(self) -> str:
        return self.group.title


class GridModel(QAbstractListModel):
    """Rows: a day's header, or a row of justified tiles. QML's ListView only
    makes the visible ones. Elements are counted by their place in the view."""

    KIND, TITLE, COUNT, TILES, HEIGHT, DAY_CHECKED = range(Qt.ItemDataRole.UserRole + 1,
                                                          Qt.ItemDataRole.UserRole + 7)

    toggle_one = Signal(object)  # Path
    # The whole selection to apply, its undo text, and a gesture: steps with
    # the same gesture are undone together.
    apply_selection = Signal(object, str, object)
    open_large = Signal(object)  # Path
    trash_one = Signal(object)  # Path
    currentRowChanged = Signal(int)  # The row to bring into sight.

    def __init__(self, selection, stars, thumb_key, parent=None) -> None:
        super().__init__(parent)
        self.selection = selection  # () -> Selection
        self.stars = stars  # path -> 0 to 3
        self.thumb_key = thumb_key  # path -> int, for the thumbnails' provider
        self.checks = True  # The checks reach the photos shown (not in the trash).
        self.grouping = by_day()  # How the view is cut into groups.
        self.elements: list[Element] = []
        self.days: list[Day] = []
        self.rows: list[Row] = []
        self.width = 0
        self.row_height = ROW_HEIGHT
        self.header_height = HEADER_HEIGHT
        self.current = -1
        self._row_of: list[int] = []
        self._x: list[float] = []  # Centre of each tile in its row.
        self._index: dict[Path, int] = {}
        self._gesture = 0
        self._sweeping = False
        self.set_anchor(None)

    # -- contents ---------------------------------------------------------------

    def set_elements(self, elements: list[Element], keep: Path | None = None) -> None:
        self.elements = elements
        self._index = {e.path: i for i, e in enumerate(elements)}
        self.days, start = [], 0
        for group in self.grouping.groups(elements):
            n = len(group.elements)
            self.days.append(Day(group, start, start + n, [tile_proportions(e) for e in group.elements]))
            start += n
        self.current = self._index.get(keep, 0 if elements else -1)
        self._layout()

    def set_grouping(self, grouping) -> bool:
        """Group the view another way (core/attributes.Grouping)."""
        if grouping == self.grouping:
            return False
        self.grouping = grouping
        current = self.element(self.current)
        self.set_elements(self.elements, current.path if current else None)
        return True

    def tile_width(self, i: int) -> int:
        """The width of element ``i``'s tile, in pixels (0 if not laid out)."""
        row = self.rowOf(i)
        if row < 0 or row >= len(self.rows):
            return 0
        return next((round(w) for k, w, _ in self.rows[row].tiles if k == i), 0)

    def group_of(self, row: int):
        """The group a header row heads (core/attributes.Group)."""
        return self.days[self.rows[row].day].group

    def set_width(self, width: int) -> bool:
        if width == self.width or width < 100:
            return False
        self.width = width
        self._layout()
        return True

    def set_sizes(self, row_height: int, header_height: int) -> bool:
        """The photos' size (the « Affichage » slider) or the text's changed."""
        row_height = max(MIN_ROW_HEIGHT, min(MAX_ROW_HEIGHT, row_height))
        if (row_height, header_height) == (self.row_height, self.header_height):
            return False
        self.row_height, self.header_height = row_height, header_height
        self._layout()
        return True

    def _layout(self) -> None:
        rows: list[Row] = []
        row_of = [0] * len(self.elements)
        xs = [0.0] * len(self.elements)
        if self.width:
            for d, day in enumerate(self.days):
                rows.append(Row("day", d, header=self.header_height))
                sizes = justify(day.proportions, self.width, self.row_height, GAP)
                row, x = None, 0
                for i, (w, h) in enumerate(sizes, day.first):
                    if row is None or x + w > self.width + 1:
                        row, x = Row("tiles", d), 0
                        rows.append(row)
                    row.tiles.append((i, w, h))
                    row_of[i] = len(rows) - 1
                    xs[i] = x + w / 2
                    x += w + GAP
        self.beginResetModel()
        self.rows, self._row_of, self._x = rows, row_of, xs
        self.endResetModel()

    @Slot(int, result=bool)
    def relayout(self, width: int) -> bool:
        """The grid's width changed: the rows are justified again."""
        return self.set_width(width)

    @Slot(result=int)
    def currentElement(self) -> int:
        return self.current

    def element(self, i: int) -> Element | None:
        return self.elements[i] if 0 <= i < len(self.elements) else None

    def index_of(self, path: Path) -> int:
        return self._index.get(path, -1)

    @Slot(int, result=int)
    def rowOf(self, i: int) -> int:
        return self._row_of[i] if 0 <= i < len(self._row_of) else -1

    @Slot(int, result=int)
    def firstElementOfRow(self, row: int) -> int:
        """The element at the top of the screen, to keep it there when the
        rows are laid out again (the window's width changed)."""
        for r in range(max(row, 0), len(self.rows)):
            if self.rows[r].tiles:
                return self.rows[r].tiles[0][0]
        return -1

    def marks_changed(self) -> None:
        """Checks or stars changed: the visible rows are asked again."""
        if self.rows:
            self.dataChanged.emit(self.index(0), self.index(len(self.rows) - 1),
                                  [self.TILES, self.DAY_CHECKED])

    def day_paths(self, row: int) -> list[Path]:
        day = self.days[self.rows[row].day]
        return [e.path for e in self.elements[day.first:day.last]]

    # -- Qt model ---------------------------------------------------------------

    def roleNames(self):
        return {self.KIND: QByteArray(b"kind"), self.TITLE: QByteArray(b"title"),
                self.COUNT: QByteArray(b"count"), self.TILES: QByteArray(b"tiles"),
                self.HEIGHT: QByteArray(b"rowHeight"), self.DAY_CHECKED: QByteArray(b"dayChecked")}

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.rows):
            return None
        row = self.rows[index.row()]
        day = self.days[row.day]
        if role == self.KIND:
            return row.kind
        if role == self.HEIGHT:
            return row.height
        if role == self.TITLE:
            return day.title
        if role == self.COUNT:
            return plural(day.last - day.first, "photo")
        if role == self.DAY_CHECKED:
            selection = self.selection()
            return all(e.path in selection for e in self.elements[day.first:day.last])
        if role == self.TILES:
            return [self._tile(i, w, h) for i, w, h in row.tiles]
        return None

    def _tile(self, i: int, w: int, h: int) -> dict:
        e = self.elements[i]
        image = previews.has_preview(e)
        return {"i": i, "w": w, "h": h, "name": e.name, "image": image,
                "thumb": self.thumb_key(e.path) if image else -1,
                "ext": e.extension.lstrip(".").upper() or "?",
                "checked": e.path in self.selection(), "checkable": self.checks,
                "stars": self.stars(e.path),
                "current": i == self.current}

    # -- the current photo ------------------------------------------------------

    def set_current(self, i: int) -> None:
        if i == self.current or not 0 <= i < len(self.elements):
            return
        old = self.current
        self.current = i
        for row in {self.rowOf(old), self.rowOf(i)} - {-1}:
            self.dataChanged.emit(self.index(row), self.index(row), [self.TILES])
        self.currentRowChanged.emit(self.rowOf(i))

    def _moved(self, key: int, page_rows: int) -> int:
        """Where an arrow (or page, home, end) takes the current photo."""
        i, n = self.current, len(self.elements)
        if n == 0:
            return -1
        if i < 0:
            return 0
        if key == K.Key_Left:
            return max(i - 1, 0)
        if key == K.Key_Right:
            return min(i + 1, n - 1)
        if key == K.Key_Home:
            return 0
        if key == K.Key_End:
            return n - 1
        steps = {K.Key_Up: -1, K.Key_Down: 1, K.Key_PageUp: -page_rows, K.Key_PageDown: page_rows}[key]
        row, step = self._row_of[i], (1 if steps > 0 else -1)
        for _ in range(abs(steps)):
            r = row + step
            while 0 <= r < len(self.rows) and not self.rows[r].tiles:
                r += step
            if not 0 <= r < len(self.rows):
                break
            row = r
        if row == self._row_of[i]:
            return i
        x = self._x[i]
        return min((t[0] for t in self.rows[row].tiles), key=lambda j: abs(self._x[j] - x))

    # -- checking, file manager style ---------------------------------------------

    def set_anchor(self, path: Path | None, checks: bool = True) -> None:
        """Where the next range starts, and whether it checks or unchecks."""
        self._anchor = path
        self._anchor_checks = checks
        self._base: frozenset[Path] | None = None  # The checks before the range.
        self._after: frozenset[Path] | None = None  # The checks the range left.

    def _toggle(self, i: int) -> None:
        path = self.elements[i].path
        self.toggle_one.emit(path)
        self.set_anchor(path, path in self.selection())

    def _apply_range(self, target: int, gesture) -> None:
        """Checks = those before the range, plus (or minus) anchor..target."""
        anchor = self.index_of(self._anchor) if self._anchor is not None else -1
        if anchor < 0:
            self.set_anchor(self.elements[target].path)
            anchor = target
        now = self.selection().snapshot()
        if self._base is None or now != self._after:
            self._base = now  # Something else changed the checks: start from them.
        low, high = sorted((anchor, target))
        paths = frozenset(e.path for e in self.elements[low:high + 1])
        if self._anchor_checks:
            after, text = self._base | paths, "Cocher plusieurs photos"
        else:
            after, text = self._base - paths, "Décocher plusieurs photos"
        self._after = after
        self.apply_selection.emit(after, text, gesture)

    @Slot(int)
    def mark(self, i: int) -> None:
        """The round mark: checks or unchecks this photo."""
        if 0 <= i < len(self.elements) and self.checks:
            self._toggle(i)

    @Slot(int, int)
    def press(self, i: int, modifiers: int) -> None:
        if not 0 <= i < len(self.elements):
            return
        self.set_current(i)
        if not self.checks:
            return
        if modifiers & SHIFT:
            self._apply_range(i, None)
        elif modifiers & CTRL:
            self._toggle(i)
        else:
            self.set_anchor(self.elements[i].path)

    @Slot(int)
    def doubleClick(self, i: int) -> None:
        if 0 <= i < len(self.elements):
            self.open_large.emit(self.elements[i].path)

    @Slot(int, int, int, result=bool)
    def key(self, key: int, modifiers: int, page_rows: int = PAGE_ROWS) -> bool:
        """A key on the grid; True if it was used."""
        shift, ctrl = bool(modifiers & SHIFT), bool(modifiers & CTRL)
        if key in (K.Key_Left, K.Key_Right, K.Key_Up, K.Key_Down, K.Key_PageUp,
                   K.Key_PageDown, K.Key_Home, K.Key_End):
            new = self._moved(key, max(page_rows, 1))
            if new < 0:
                return True
            self.set_current(new)
            if shift and self.checks:
                if not self._sweeping:
                    self._sweeping = True
                    self._gesture += 1
                self._apply_range(new, ("sweep", self._gesture))
            elif not ctrl:
                self.set_anchor(self.elements[new].path)
            return True
        element = self.element(self.current)
        if element is None:
            return False
        if key in (K.Key_Return, K.Key_Enter):
            self.open_large.emit(element.path)
            return True
        if not self.checks:
            return False
        if key == K.Key_Space:
            self._toggle(self.current)
            return True
        if key == K.Key_Delete:
            self.trash_one.emit(element.path)
            return True
        return False

    @Slot(int)
    def keyReleased(self, key: int) -> None:
        if key == K.Key_Shift:
            self._sweeping = False  # The next Shift + arrows is a new undo step.

    @Slot()
    def selectAll(self) -> None:
        """Ctrl-A: the whole view is checked, the other checks stay."""
        if self.checks:
            paths = frozenset(e.path for e in self.elements)
            self.apply_selection.emit(self.selection().snapshot() | paths, "Tout cocher", None)
