"""The grid of the QML page: justified rows grouped by day, and its gestures.

QML draws and passes on clicks and keys; everything that decides lives here,
testable without QML. The gestures (CLAUDE.md, « Comportements
d'interface »):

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

« Les meilleures » (core/best, docs/maquette/Resume.html): by year or by
month, ``summary`` shows a square cell per month or per day, its best photo
and what it was; a click on it goes down a level (``drill``, the page's).
``members`` are then the view's elements still (what the actions act on),
``elements`` the cells' photos (what the grid shows).
"""

from __future__ import annotations

from bisect import bisect_right
from itertools import repeat
from operator import is_
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt, Signal, Slot

from photospaces.core import previews
from photospaces.core.edits import edited_proportions
from photospaces.core.displays import MAX_PROPORTIONS, MIN_PROPORTIONS, justify_rows, tile_proportions
from photospaces.core.elements import Element
from photospaces.core.attributes import Group, by_day
from photospaces.core.best import summed_up
from photospaces.quick.text import MONTHS, plural

WEEKDAYS = ("Lun.", "Mar.", "Mer.", "Jeu.", "Ven.", "Sam.", "Dim.")

ROW_HEIGHT = 180  # Height of a row of photos, by default (the « Affichage » slider).
MIN_ROW_HEIGHT, MAX_ROW_HEIGHT = 100, 400
GRID_STEP = 20  # One notch of the slider, the wheel or Ctrl +.
GAP = 12  # Between tiles and between rows, as in the mockup.
HEADER_HEIGHT = 64  # A day's card, and the gap under it, for 16 px text.
PAGE_ROWS = 3  # Page up / page down.

SHIFT = Qt.KeyboardModifier.ShiftModifier.value
CTRL = Qt.KeyboardModifier.ControlModifier.value
K = Qt.Key


@dataclass(slots=True)
class Row:
    kind: str  # « day », « tiles », or « cells » (« Les meilleures »)
    day: int  # Index in GridModel.days
    first: int = 0  # Its first element.
    # Its tiles' widths, from ``first`` on; shared with the rows kept for its
    # day (GridModel._laid): read, never changed.
    widths: list[int] = field(default_factory=list)
    tile_height: int = 0
    header: int = HEADER_HEIGHT  # A day's card follows the text's size.
    caption: int = 0  # Under its tiles (cells: their captions).

    @property
    def tiles(self) -> list[tuple[int, int, int]]:
        """(element, width, height) of each tile: made when the row is shown."""
        h = self.tile_height
        return [(self.first + k, w, h) for k, w in enumerate(self.widths)]

    @property
    def height(self) -> int:
        return self.header if self.kind == "day" else self.tile_height + self.caption + GAP

    def x(self, i: int) -> float:
        """The centre of element ``i``'s tile in the row."""
        k = i - self.first
        return sum(self.widths[:k]) + GAP * k + self.widths[k] / 2


@dataclass
class Day:
    """A group of the view (core/attributes.Group): by default, a day."""

    group: Group
    first: int  # Elements first..last-1
    last: int
    proportions: tuple[float, ...]

    @property
    def title(self) -> str:
        return self.group.title


class GridModel(QAbstractListModel):
    """Rows: a day's header, or a row of justified tiles. QML's ListView only
    makes the visible ones. Elements are counted by their place in the view."""

    KIND, TITLE, COUNT, TILES, HEIGHT, DAY_CHECKED = range(Qt.ItemDataRole.UserRole + 1,
                                                          Qt.ItemDataRole.UserRole + 7)
    drilled = Signal(int)  # A cell of « Les meilleures » clicked: its index.

    toggle_one = Signal(object)  # Path
    # The whole selection to apply, its undo text, and a gesture: steps with
    # the same gesture are undone together.
    apply_selection = Signal(object, str, object)
    open_large = Signal(object)  # Path
    trash_one = Signal(object)  # Path
    currentRowChanged = Signal(int)  # The row to bring into sight.

    def __init__(self, selection, stars, thumb_key, parent=None, away=None) -> None:
        super().__init__(parent)
        self.away = away  # element -> its disk is not here (core/library.Library.is_unplugged).
        self.selection = selection  # () -> Selection
        self.stars = stars  # path -> 0 to 3
        self.thumb_key = thumb_key  # path -> int, for the thumbnails' provider
        self.edited = None  # () -> the recipes by identity (given by the page: core/edits.EditStore.recipes).
        self._recipes: dict = {}
        self.picture = None  # member -> image address, for what is not a photo (a face's extract)
        self.seen_by = None  # addresses -> None: told the thumbnails on screen (quick/providers.ThumbMaker.seen)
        self._seen_rows = (-1, -1)
        self.checks = True  # The checks reach the photos shown (not in the trash).
        self.grouping = by_day()  # How the view is cut into groups.
        self.own_groups = None  # A source that groups its members itself (faces, by likeness).
        self.elements: list[Element] = []
        self.members: list[Element] = []  # The view's (``elements`` too but in « Les meilleures »).
        self.summary = False  # « Les meilleures » asked (it shows by year or by month).
        self.best = None  # core/best.Best, given by the page.
        self.cells: list = []  # In « Les meilleures »: the cell of each element shown.
        self.days: list[Day] = []
        self.rows: list[Row] = []
        self.width = 0
        self.row_height = ROW_HEIGHT
        self.header_height = HEADER_HEIGHT
        self.current = -1
        # Rows of tiles: the first element of each, and its row's index
        # (rowOf by bisection: nothing kept per element; perf review).
        self._laid: dict[tuple[float, ...], list] = {}  # A day's proportions → its rows.
        self._laid_for: tuple[int, int] | None = None  # The width and height they were laid at.
        self._firsts: list[int] = []
        self._tile_rows: list[int] = []
        self._index: dict[Path, int] = {}
        self._gesture = 0
        self._sweeping = False
        self.set_anchor(None)

    # -- contents ---------------------------------------------------------------

    @property
    def summarised(self) -> bool:
        """Whether « Les meilleures » shows now (asked, by year or month, and
        a view grouped by date)."""
        return (self.summary and self.best is not None and self.own_groups is None
                and summed_up(self.grouping))

    def set_elements(self, elements: list[Element], keep: Element | None = None) -> None:
        """``keep``: the photo to stay the current one, if still there."""
        self.members = elements
        self._index = None  # Made when first asked (a path's hash costs; perf review).
        self.days, start, self.cells = [], 0, []
        self._recipes = self.edited() if self.edited is not None else {}  # Read once for the view.
        if self.summarised:
            shown = []
            for group in self.grouping.groups(elements):
                cells = self.best.cells(self.grouping, group.elements)
                self.cells += cells
                shown += [c.best for c in cells]
                self.days.append(Day(group, start, start + len(cells), (1.0,) * len(cells)))
                start += len(cells)
            self.elements = shown
        else:
            self.elements = elements
            for group in (self.own_groups or self.grouping).groups(elements):
                n = len(group.elements)
                self.days.append(Day(group, start, start + n, tuple(map(self._proportions, group.elements))))
                start += n
        self.current = self._find(keep) if keep is not None else -1
        if self.current < 0:
            self.current = 0 if elements else -1
        self._layout()

    def _proportions(self, element: Element) -> float:
        """Its tile's: the photo as edited (``edited``, given by the page:
        core/edits.EditStore.proportions), else as its file is."""
        if self._recipes and element.element is element:
            recipe = self._recipes.get(element.id)
            edited = edited_proportions(element, recipe) if recipe is not None else None
            if edited:
                return min(MAX_PROPORTIONS, max(MIN_PROPORTIONS, edited))
        return tile_proportions(element)

    def edits_changed(self) -> None:
        """A recipe changed: the tiles' proportions and images again (only the
        days whose proportions changed are laid out again: ``_laid``)."""
        self.set_elements(self.members, self.element(self.current))

    def _find(self, element: Element) -> int:
        """Where ``element`` is now: the same object, found by identity in C
        (hashing 50 000 paths for one photo took 36 ms; perf review); if it
        was made again (its date read, a new identity), by its path."""
        try:
            return list(map(is_, self.elements, repeat(element))).index(True)
        except ValueError:
            return self.index_of(element.key)

    def set_grouping(self, grouping, summary: bool | None = None) -> bool:
        """Group the view another way (core/attributes.Grouping); ``summary``:
        « Les meilleures » or not, if said."""
        summary = self.summary if summary is None else summary
        if (grouping, summary) == (self.grouping, self.summary):
            return False
        self.grouping, self.summary = grouping, summary
        current = self.element(self.current)
        self.set_elements(self.members, current)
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
        firsts: list[int] = []
        tile_rows: list[int] = []
        if self.width:
            # A day's rows depend on its proportions alone, at this width and
            # height: kept, a view shown again, a photo to the trash, an undo
            # lay out only the days that changed (perf review, 2026-12-19).
            # Searches add days of their own: past a bound, it starts again.
            if self._laid_for != (self.width, self.row_height) or len(self._laid) > 4 * len(self.days) + 10000:
                self._laid, self._laid_for = {}, (self.width, self.row_height)
            laid = self._laid
            # « Les meilleures »: squares of the photos' size, as many as fit, not stretched.
            side, cells = self.row_height, self.summarised
            per = max(1, (self.width + GAP) // (side + GAP))
            caption = self.header_height * 3 // 4 if cells else 0  # Two lines, by the text's size.
            for d, day in enumerate(self.days):
                if cells:
                    rows.append(Row("day", d, header=self.header_height))
                    for first in range(day.first, day.last, per):
                        firsts.append(first)
                        tile_rows.append(len(rows))
                        rows.append(Row("cells", d, first, [side] * min(per, day.last - first), side,
                                        caption=caption))
                    continue
                rows.append(Row("day", d, header=self.header_height))
                first = day.first
                day_rows = laid.get(day.proportions)
                if day_rows is None:
                    day_rows = laid[day.proportions] = justify_rows(
                        day.proportions, self.width, self.row_height, GAP)
                for widths, h in day_rows:
                    firsts.append(first)
                    tile_rows.append(len(rows))
                    rows.append(Row("tiles", d, first, widths, h))
                    first += len(widths)
        self.beginResetModel()
        self.rows, self._firsts, self._tile_rows = rows, firsts, tile_rows
        self._seen_rows = (-1, -1)  # Other photos may be on the same rows now.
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
        if self._index is None:
            self._index = {e.key: i for i, e in enumerate(self.elements)}
        return self._index.get(path, -1)

    @Slot(int, result=int)
    def rowOf(self, i: int) -> int:
        if not 0 <= i < len(self.elements) or not self._firsts:
            return -1
        return self._tile_rows[bisect_right(self._firsts, i) - 1]

    @Slot(int, result=int)
    def firstElementOfRow(self, row: int) -> int:
        """The element at the top of the screen, to keep it there when the
        rows are laid out again (the window's width changed)."""
        for r in range(max(row, 0), len(self.rows)):
            if self.rows[r].widths:
                return self.rows[r].first
        return -1

    def marks_changed(self) -> None:
        """Checks or stars changed: the visible rows are asked again."""
        if self.rows:
            self.dataChanged.emit(self.index(0), self.index(len(self.rows) - 1),
                                  [self.TILES, self.DAY_CHECKED])

    @Slot(int, int)
    def seen(self, first: int, last: int) -> None:
        """The rows on screen (QML, while scrolling): their thumbnails are made
        before any other."""
        if self.seen_by is None or (first, last) == self._seen_rows:
            return
        self._seen_rows = (first, last)
        found = []
        for r in range(max(first, 0), min(last + 1, len(self.rows))):
            for i, _, _ in self.rows[r].tiles:
                e = self.elements[i]
                if e.element is e and previews.has_preview(e.element):
                    found.append(self.thumb_key.address(e.path))
        self.seen_by(found)

    def day_paths(self, row: int) -> list[Path]:
        day = self.days[self.rows[row].day]
        return [e.key for e in self.elements[day.first:day.last]]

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
            if self.cells:  # « 1 942 photos · la meilleure de chaque mois ».
                level = "mois" if self.grouping.level.key == "year" else "jour"
                n = len(day.group.elements)
                return f"{plural(n, day.group.elements[0].kind_word[0])} · la meilleure de chaque {level}"
            return plural(day.last - day.first, self.elements[day.first].kind_word[0])
        if role == self.DAY_CHECKED:
            selection = self.selection()
            return all(e.key in selection for e in self.elements[day.first:day.last])
        if role == self.TILES:
            if row.kind == "cells":
                return [self._cell(i, w, h) for i, w, h in row.tiles]
            return [self._tile(i, w, h) for i, w, h in row.tiles]
        return None

    def _cell(self, i: int, w: int, h: int) -> dict:
        """A cell of « Les meilleures »: its best photo, its period and count,
        what it was (made now, for the cells shown only)."""
        cell = self.cells[i]
        e = cell.best
        image = previews.has_preview(e)
        value = cell.group.value  # A month's first day (date), or a day's ordinal.
        if self.grouping.level.key == "year":
            label = MONTHS[value.month - 1].capitalize()
        else:
            day = date.fromordinal(value)
            label = f"{WEEKDAYS[day.weekday()]} {day.day}"
        return {"i": i, "w": w, "h": h, "image": image, "name": e.name,
                "src": self.thumb_key.address(e.path, later=True) if image else "",
                "ext": e.extension.lstrip(".").upper() or "?",
                "label": label, "count": len(cell.elements), "caption": cell.caption,
                "stars": self.stars(e.path), "current": i == self.current}

    def _tile(self, i: int, w: int, h: int) -> dict:
        e = self.elements[i]
        photo = e.element is e  # A photo, or a face (core/naming): its extract.
        image = previews.has_preview(e.element)
        src = (self.thumb_key.address(e.path, later=True) if photo else self.picture(e)) if image else ""
        return {"i": i, "w": w, "h": h, "name": e.name, "image": image, "src": src,
                "ext": e.extension.lstrip(".").upper() or "?",
                "checked": e.key in self.selection(), "checkable": self.checks,
                "stars": self.stars(e.path) if photo else 0,
                "caption": getattr(e, "caption", ""),  # A card's (a camera): what it says under its name.
                "version": bool(photo and e.derived_from),  # Made from another photo (core/versions).
                "away": bool(photo and self.away is not None and self.away(e)),  # Its disk unplugged.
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
        start = self.rowOf(i)
        row, step = start, (1 if steps > 0 else -1)
        for _ in range(abs(steps)):
            r = row + step
            while 0 <= r < len(self.rows) and not self.rows[r].widths:
                r += step
            if not 0 <= r < len(self.rows):
                break
            row = r
        if row == start:
            return i
        x, target = self.rows[start].x(i), self.rows[row]
        return min((t[0] for t in target.tiles), key=lambda j: abs(target.x(j) - x))

    # -- checking, file manager style ---------------------------------------------

    def set_anchor(self, path: Path | None, checks: bool = True) -> None:
        """Where the next range starts, and whether it checks or unchecks."""
        self._anchor = path
        self._anchor_checks = checks
        self._base: frozenset[Path] | None = None  # The checks before the range.
        self._after: frozenset[Path] | None = None  # The checks the range left.

    def _toggle(self, i: int) -> None:
        path = self.elements[i].key
        self.toggle_one.emit(path)
        self.set_anchor(path, path in self.selection())

    def _apply_range(self, target: int, gesture) -> None:
        """Checks = those before the range, plus (or minus) anchor..target."""
        anchor = self.index_of(self._anchor) if self._anchor is not None else -1
        if anchor < 0:
            self.set_anchor(self.elements[target].key)
            anchor = target
        now = self.selection().snapshot()
        if self._base is None or now != self._after:
            self._base = now  # Something else changed the checks: start from them.
        low, high = sorted((anchor, target))
        paths = frozenset(e.key for e in self.elements[low:high + 1])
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
        if self.cells:  # A cell is a door: down a level.
            self.drilled.emit(i)
            return
        if not self.checks:
            return
        if modifiers & SHIFT:
            self._apply_range(i, None)
        elif modifiers & CTRL:
            self._toggle(i)
        else:
            self.set_anchor(self.elements[i].key)

    @Slot(int)
    def doubleClick(self, i: int) -> None:
        if self.cells:
            return  # The first click went down already.
        if 0 <= i < len(self.elements):
            self.open_large.emit(self.elements[i].element.path)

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
            elif not ctrl and not self.cells:
                self.set_anchor(self.elements[new].key)
            return True
        element = self.element(self.current)
        if element is None:
            return False
        if self.cells:  # « Les meilleures »: Enter goes down a level, nothing else.
            if key in (K.Key_Return, K.Key_Enter):
                self.drilled.emit(self.current)
                return True
            return False
        if key in (K.Key_Return, K.Key_Enter):
            self.open_large.emit(element.element.path)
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
        if self.checks and not self.cells:
            paths = frozenset(e.key for e in self.elements)
            self.apply_selection.emit(self.selection().snapshot() | paths, "Tout cocher", None)
