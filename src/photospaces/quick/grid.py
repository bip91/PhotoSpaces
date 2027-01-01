"""The grid of the QML page: its rows, its current photo, and its gestures.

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

What it shows of the view, how it lays it out and what a click does is a
mode's (quick/gridmodes.GridMode): the photos grouped as chosen, grouped by
their source (faces), or the episodes (``summary``: a cell per episode, a
door to its photos). ``members`` are the view's elements (what the actions
act on), ``elements`` what the mode shows of them (the same but in the
episodes: the cells' photos).
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable
from contextlib import contextmanager
from itertools import chain, islice, repeat
from operator import is_
from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt, Signal, Slot

from photospaces.core import previews
from photospaces.core.attributes import by_day
from photospaces.core.elements import Element
from photospaces.quick.gridmodes import HEADER_HEIGHT, Day, GridMode, OwnGroups, Photos, Row

ROW_HEIGHT = 180  # Height of a row of photos, by default (the « Affichage » slider).
MIN_ROW_HEIGHT, MAX_ROW_HEIGHT = 100, 400
GRID_STEP = 20  # One notch of the slider, the wheel or Ctrl +.
NEXT_FACES = 80  # The faces cut ahead, after the last on screen: each reads its whole photo (~250 ms).
PAGE_ROWS = 3  # Page up / page down.

SHIFT = Qt.KeyboardModifier.ShiftModifier.value
CTRL = Qt.KeyboardModifier.ControlModifier.value
K = Qt.Key


class GridModel(QAbstractListModel):
    """Rows: a day's header, or a row of justified tiles. QML's ListView only
    makes the visible ones. Elements are counted by their place in the view."""

    KIND, TITLE, COUNT, TILES, HEIGHT, DAY_CHECKED, VERBS = range(
        Qt.ItemDataRole.UserRole + 1, Qt.ItemDataRole.UserRole + 8)
    scrolled = Signal()  # Other rows on screen.
    drilled = Signal(int)  # An episode's cell clicked: its index.
    modeChanged = Signal()  # Another way of showing (quick/gridmodes): it may not be for every display.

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
        self.recipes: dict = {}  # Read once for the view.
        self.written = None  # element -> something is written on its back (given by the page: quick/backs).
        self.copies: dict[str, str] = {}  # « ×2 ▸ »: the badge of a photo here several times, by id.
        self.under: dict[str, int] = {}  # How many of its copies are hidden under it.
        self.versions: dict[str, str] = {}  # The badge of a version or original, by id (presentation/originals).
        self.seen_by = None  # addresses -> None: told the thumbnails on screen (quick/providers.ThumbMaker.seen)
        self.next_by = None  # addresses -> None: told the faces that come next (quick/providers.FaceImages.ahead)
        self._seen_rows = (-1, -1)
        self.checks = True  # The checks reach the photos shown (not in the trash).
        self.grouping = by_day()  # How the view is cut into groups.
        self.own_groups = None  # A source that groups its members itself (faces, by likeness).
        self.elements: list[Element] = []
        self.members: list[Element] = []  # The view's (``elements`` too but in the episodes).
        self.summary = False  # The episodes asked.
        self.by_episodes = True  # The view's photos can show by episode (not the trash's).
        # Its modes, asked in order (GridMode.wanted): the photos last, always wanted.
        self._modes: list[GridMode] = [OwnGroups(self), Photos(self)]
        self.mode: GridMode = self._modes[-1]
        self.days: list[Day] = []
        self.rows: list[Row] = []
        self.width = 0
        self.row_height = ROW_HEIGHT
        self.header_height = HEADER_HEIGHT
        self.current = -1
        self._held: list = []  # The row whose place on screen is kept: before, now (held).
        self._acted: frozenset = frozenset()  # What an action is taking away (acting_on).
        # Rows of tiles: the first element of each, and its row's index
        # (rowOf by bisection: nothing kept per element; perf review).
        self._firsts: list[int] = []
        self._tile_rows: list[int] = []
        self._index: dict[Path, int] = {}
        self._gesture = 0
        self._sweeping = False
        self.set_anchor(None)

    # -- contents ---------------------------------------------------------------

    def offer(self, mode: GridMode) -> None:
        """Another way to show the view (the episodes, given by the page),
        asked before the photos."""
        self._modes.insert(len(self._modes) - 1, mode)

    def _chosen(self) -> GridMode:
        """The mode the view and the person's choice call for."""
        return next(m for m in self._modes if m.wanted())

    @property
    def summarised(self) -> bool:
        """Whether the grid shows less than the view (the episodes)."""
        return self.mode.summarises

    def set_elements(self, elements: list[Element], keep: Element | None = None) -> None:
        """``keep``: the photo to stay the current one, if still there; else
        the one that took its place (``_resumed``)."""
        shown = self.elements
        held = self._on_screen() if keep is not None else -1
        held_row = self.rowOf(held)
        mode = self._chosen()
        changed, self.mode = mode is not self.mode, mode
        self.members = elements
        self._index = None  # Made when first asked (a path's hash costs; perf review).
        self.recipes = self.edited() if self.edited is not None else {}
        self.elements, self.days = mode.fill(elements)
        self.current = self._resumed(shown, keep) if keep is not None else -1
        if self.current < 0:
            self.current = 0 if self.elements else -1
        self._layout()
        still = self._still(shown, held) if held_row >= 0 else -1
        self._held = [held_row, self.rowOf(still), self.elements[still].key != shown[held].key] if still >= 0 else []
        if changed:
            self.modeChanged.emit()

    def _on_screen(self) -> int:
        """The element whose place on screen is kept when the rows change: what
        an action takes away, else the current photo, else the first shown; the
        person may have scrolled away from the current one."""
        first, last = self._seen_rows
        if last < 0:  # Not said (yet): the current one.
            return self.current
        acted = next((i for i, e in enumerate(self.elements) if e.key in self._acted), -1) if self._acted else -1
        for i in (acted, self.current):
            if i >= 0 and first <= self.rowOf(i) <= last:
                return i
        return self.firstElementOfRow(first)

    def _still(self, shown: list[Element], place: int) -> int:
        """Where the element at ``place`` of what was ``shown`` is now; gone, or
        acted on: the next one still there, else the one before."""
        for e in chain(islice(shown, place, None), reversed(shown[:place])):
            found = -1 if e.key in self._acted else self.index_of(e.key)
            if found >= 0:
                return found
        return -1

    @Slot(result="QVariantList")
    def held(self):
        """[the row whose place on screen is to be kept, as it was, the row it
        is now, whether another photo took its place]; [] at a new view (QML,
        once after the rows changed)."""
        held, self._held = self._held, []
        return held

    @Slot(int, result=int)
    def headOf(self, row: int) -> int:
        """The header just above a row, else the row itself: a band's first
        photos are not brought into sight without its title."""
        return row - 1 if 0 < row < len(self.rows) and self.rows[row - 1].kind == "day" else row

    def edits_changed(self) -> None:
        """A recipe changed: the tiles' proportions and images again (only the
        days whose proportions changed are laid out again: Photos._laid)."""
        self.set_elements(self.members, self.element(self.current))

    @contextmanager
    def acting_on(self, keys: Iterable):
        """While an action takes these out of their place (faces named, photos
        confirmed): the current one is then what follows the first of them,
        not where they went, nor the top of the view."""
        self._acted = frozenset(keys)
        try:
            yield
        finally:
            self._acted = frozenset()

    def _resumed(self, shown: list[Element], keep: Element) -> int:
        """Where the current photo is among the elements now; gone, or acted
        on: the next one still there of what was ``shown``, else the one before."""
        acted = self._acted
        if not acted or keep.key not in acted:
            found = self.find(keep)
            if found >= 0:
                return found
        place = next((i for i, e in enumerate(shown) if (e.key in acted if acted else e is keep)), None)
        if place is None:
            return self.find(keep)
        found = self._still(shown, place)
        if found < 0:
            return self.find(keep)
        if self._anchor is not None:
            self.set_anchor(self.elements[found].key)  # The next range starts from here.
        return found

    def find(self, element: Element) -> int:
        """Where ``element`` is now: the same object, found by identity in C
        (hashing 50 000 paths for one photo took 36 ms; perf review); if it
        was made again (its date read, a new identity), by its path."""
        try:
            return list(map(is_, self.elements, repeat(element))).index(True)
        except ValueError:
            return self.index_of(element.key)

    def set_grouping(self, grouping, summary: bool | None = None, lay: bool = True) -> bool:
        """Group the view another way (core/attributes.Grouping); ``summary``:
        the episodes or not, if said; ``lay``: laid out now (else by the
        next ``set_elements``)."""
        summary = self.summary if summary is None else summary
        if (grouping, summary) == (self.grouping, self.summary):
            return False
        self.grouping, self.summary = grouping, summary
        if not lay:
            return True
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
        """The group a header row heads (core/attributes.Group; None: a band of episodes)."""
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
        held = self._on_screen()
        held_row = self.rowOf(held)
        self.row_height, self.header_height = row_height, header_height
        self._layout()
        self._held = [held_row, self.rowOf(held), False] if held_row >= 0 else []
        return True

    def _layout(self) -> None:
        rows: list[Row] = []
        firsts: list[int] = []
        tile_rows: list[int] = []
        if self.width:
            self.mode.start()
            for d, day in enumerate(self.days):
                self.mode.lay(d, day, rows, firsts, tile_rows)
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
        if (first, last) == self._seen_rows:
            return
        self._seen_rows = (first, last)
        self.scrolled.emit()
        if self.seen_by is None:
            return
        found = []
        for r in range(max(first, 0), min(last + 1, len(self.rows))):
            for i, _, _ in self.rows[r].tiles:
                e = self.elements[i]
                if previews.has_preview(e.element):
                    found.append(self.thumb_key.picture(e))
        self.seen_by(found)
        if self.next_by is not None and self.own_groups is not None:
            row = min(last, len(self.rows) - 1)
            after = next((r.first + len(r.widths) for r in reversed(self.rows[:row + 1]) if r.widths), 0)
            made = self.thumb_key.made
            coming = (self.thumb_key.picture(e) for e in self.elements[after:after + NEXT_FACES] if e.region is not None)
            self.next_by([a for a in coming if a not in made])

    def day_paths(self, row: int) -> list[Path]:
        day = self.days[self.rows[row].day]
        return [e.key for e in self.elements[day.first:day.last]]

    def day_verbs(self, row: int) -> list:
        """What the header of a band offers to say of all of it (presentation/actions.Invocation)."""
        return self.mode.verbs(self.days[self.rows[row].day])

    def set_current_in(self, row: int) -> None:
        """The current photo in the band ``row`` heads: its first, unless it
        is there already; the page does not move under the person's hand."""
        day = self.days[self.rows[row].day]
        if not day.first <= self.current < day.last:
            self.set_current(day.first, show=False)
            self.set_anchor(self.elements[day.first].key)

    # -- Qt model ---------------------------------------------------------------

    def roleNames(self):
        return {self.KIND: QByteArray(b"kind"), self.TITLE: QByteArray(b"title"),
                self.COUNT: QByteArray(b"count"), self.TILES: QByteArray(b"tiles"),
                self.HEIGHT: QByteArray(b"rowHeight"), self.DAY_CHECKED: QByteArray(b"dayChecked"),
                self.VERBS: QByteArray(b"verbs")}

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
            return self.mode.count(day)
        if role == self.DAY_CHECKED:
            selection = self.selection()
            return all(e.key in selection for e in self.elements[day.first:day.last])
        if role == self.VERBS:
            return [v.label for v in self.mode.verbs(day)] if row.kind == "day" else []
        if role == self.TILES:
            return [self.mode.tile(i, w, h) for i, w, h in row.tiles]
        return None

    # -- the current photo ------------------------------------------------------

    def set_current(self, i: int, show: bool = True) -> None:
        """``show``: its row is brought into sight."""
        if i == self.current or not 0 <= i < len(self.elements):
            return
        old = self.current
        self.current = i
        for row in {self.rowOf(old), self.rowOf(i)} - {-1}:
            self.dataChanged.emit(self.index(row), self.index(row), [self.TILES])
        if show:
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
        """The round mark: checks or unchecks this photo, the current one now."""
        if 0 <= i < len(self.elements) and self.checking:
            self.set_current(i)
            self._toggle(i)

    @property
    def checking(self) -> bool:
        """Whether what is shown is checked by the gestures: photos (the
        mode's), and photos that can be (not in the trash: ``checks``)."""
        return self.checks and self.mode.checks

    @Slot(int, int)
    def press(self, i: int, modifiers: int) -> None:
        if not 0 <= i < len(self.elements):
            return
        self.set_current(i)
        self.mode.press(i, modifiers)

    def press_photo(self, i: int, modifiers: int) -> None:
        """A click on a photo, file manager style (quick/gridmodes.Photos)."""
        if not self.checking:
            return
        if modifiers & SHIFT:
            self._apply_range(i, None)
        elif modifiers & CTRL:
            self._toggle(i)
        else:
            self.set_anchor(self.elements[i].key)

    @Slot(int)
    def doubleClick(self, i: int) -> None:
        if 0 <= i < len(self.elements):
            self.mode.double(i)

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
            if shift and self.checking:
                if not self._sweeping:
                    self._sweeping = True
                    self._gesture += 1
                self._apply_range(new, ("sweep", self._gesture))
            elif not ctrl and self.mode.checks:
                self.set_anchor(self.elements[new].key)
            return True
        if self.element(self.current) is None:
            return False
        if key in (K.Key_Return, K.Key_Enter):
            self.mode.open(self.current)
            return True
        return self.mode.key(key, self.current)

    def key_photo(self, key: int, i: int) -> bool:
        """Space checks, Delete puts in the trash (quick/gridmodes.Photos): only
        a photo itself, never the one a face or a card stands for."""
        if not self.checking:
            return False
        if key == K.Key_Space:
            self._toggle(i)
            return True
        if key == K.Key_Delete and self.elements[i].is_element:
            self.trash_one.emit(self.elements[i].path)
            return True
        return False

    @Slot(int)
    def keyReleased(self, key: int) -> None:
        if key == K.Key_Shift:
            self._sweeping = False  # The next Shift + arrows is a new undo step.

    @Slot()
    def selectAll(self) -> None:
        """Ctrl-A: the whole view is checked, the other checks stay."""
        if self.checking:
            paths = frozenset(e.key for e in self.elements)
            self.apply_selection.emit(self.selection().snapshot() | paths, "Tout cocher", None)
