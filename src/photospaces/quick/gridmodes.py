"""The ways the grid shows a view (quick/grid.GridModel): each a GridMode.

A mode says what the grid shows of the view's members, how it lays it out
in rows, what each tile or cell carries for QML, what a click, Enter or a
double click does, and in which displays of the page it can be (« Grille |
En grand | Carte | Retouche »). The grid keeps one of each, made when first
needed (what a mode keeps, the rows laid out of each day, outlives a
change of mode), and asks the one in force; it knows none of their details.

- ``Photos``: the members grouped (by day, by month…: the person's choice),
  justified rows of tiles; the gestures of a file manager.
- ``OwnGroups``: the same, grouped by the source itself (faces alike).
- ``EpisodesMode`` (core/episodes, docs/maquette/Resume.html): a square cell
  per episode, its best photo and what it was, a band per year; a cell is a
  door to its photos (``GridModel.drilled``), nothing is checked; only in
  the grid.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from photospaces.core import previews
from photospaces.core.attributes import Group
from photospaces.core.displays import MAX_PROPORTIONS, MIN_PROPORTIONS, justify_rows, tile_proportions
from photospaces.core.edits import edited_proportions
from photospaces.core.elements import Element
from photospaces.core.episodes import DAILY, EPISODE, UNDATED, Episodes
from photospaces.core.originals import UNDER
from photospaces.quick.text import plural

GAP = 12  # Between tiles and between rows, as in the mockup.
HEADER_HEIGHT = 64  # A day's card, and the gap under it, for 16 px text.
DISPLAYS = frozenset({"grid", "large", "map", "retouch"})

WEEKDAYS = ("Lun.", "Mar.", "Mer.", "Jeu.", "Ven.", "Sam.", "Dim.")
MONTHS_SHORT = ("janv.", "févr.", "mars", "avril", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
QUARTERS_SHORT = ("Janv. – mars", "Avril – juin", "Juil. – sept.", "Oct. – déc.")


@dataclass(slots=True)
class Row:
    kind: str  # « day », « tiles », or « cells » (the episodes)
    day: int  # Index in GridModel.days
    first: int = 0  # Its first element.
    # Its tiles' widths, from ``first`` on; shared with the rows kept for its
    # day (Photos._laid): read, never changed.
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
    """A band of the grid: a group of the view (core/attributes.Group: by
    default, a day), or a band of episodes (``group`` None, its ``name``)."""

    group: Group | None
    first: int  # Elements first..last-1
    last: int
    proportions: tuple[float, ...]
    name: str = ""  # A band of episodes: « 2024 », « Janvier – mars 2019 », « Sans date ».
    count: int = 0  # Its photos (in episodes).

    @property
    def title(self) -> str:
        return self.name or self.group.title


class GridMode:
    """How the grid shows a view. A mode does not keep the view: the grid's
    ``members``, ``elements``, ``days`` and ``current`` are the state."""

    summarises = False  # Shows less than the members (what the mosaic button lights).
    displays = DISPLAYS  # The page's displays it can be in.
    elsewhere = ""  # Why it cannot be in the others (said on the greyed ones).
    checks = True  # Its tiles are photos to check (when the view's are: GridModel.checks).

    def __init__(self, grid) -> None:
        self.grid = grid

    def fill(self, members: list[Element]) -> tuple[list[Element], list[Day]]:
        """What the grid shows of these members, and its bands."""
        raise NotImplementedError

    def lay(self, d: int, day: Day, rows: list[Row], firsts: list[int], tile_rows: list[int]) -> None:
        """The rows of band ``d``: its header, then its tiles' rows (each
        noted in ``firsts`` and ``tile_rows``)."""
        raise NotImplementedError

    def start(self) -> None:
        """Before the bands are laid out (at this width and height)."""

    def count(self, day: Day) -> str:
        """Under a band's title."""
        raise NotImplementedError

    def tile(self, i: int, w: int, h: int) -> dict:
        """What QML draws of element ``i``."""
        raise NotImplementedError

    def press(self, i: int, modifiers: int) -> None:
        """A click on element ``i`` (it is the current one already)."""

    def open(self, i: int) -> None:
        """Enter on element ``i``."""

    def double(self, i: int) -> None:
        """A double click on element ``i`` (its first click was a press)."""
        self.open(i)

    def key(self, key: int, i: int) -> bool:
        """A key other than the arrows on the current element ``i``; True if used."""
        return False

    def door(self, i: int) -> tuple | None:
        """What element ``i`` opens (quick/drill.Drill): the condition that
        shows it, and its name; None: it is a photo, not a door."""
        return None

    def holding(self, element: Element) -> int:
        """Where ``element`` (a member) is in what is shown; -1: nowhere."""
        return self.grid.find(element)


class Photos(GridMode):
    """The members grouped as the person chose (``GridModel.grouping``),
    justified rows of tiles."""

    def __init__(self, grid) -> None:
        super().__init__(grid)
        # A day's rows depend on its proportions alone, at this width and
        # height: kept, a view shown again, a photo to the trash, an undo
        # lay out only the days that changed (perf review, 2026-12-19).
        self._laid: dict[tuple[float, ...], list] = {}  # A day's proportions → its rows.
        self._laid_for: tuple[int, int] | None = None  # The width and height they were laid at.

    def grouping(self):
        return self.grid.grouping

    def fill(self, members):
        days, start = [], 0
        for group in self.grouping().groups(members):
            n = len(group.elements)
            days.append(Day(group, start, start + n, tuple(map(self._proportions, group.elements))))
            start += n
        return members, days

    def _proportions(self, element: Element) -> float:
        """Its tile's: the photo as edited (the recipes read once for the
        view, GridModel.recipes), else as its file is."""
        recipes = self.grid.recipes
        if recipes and element.element is element:
            recipe = recipes.get(element.id)
            edited = edited_proportions(element, recipe) if recipe is not None else None
            if edited:
                return min(MAX_PROPORTIONS, max(MIN_PROPORTIONS, edited))
        return tile_proportions(element)

    def start(self) -> None:
        grid = self.grid
        # Searches add days of their own: past a bound, it starts again.
        if self._laid_for != (grid.width, grid.row_height) or len(self._laid) > 4 * len(grid.days) + 10000:
            self._laid, self._laid_for = {}, (grid.width, grid.row_height)

    def lay(self, d, day, rows, firsts, tile_rows):
        grid = self.grid
        rows.append(Row("day", d, header=grid.header_height))
        first = day.first
        day_rows = self._laid.get(day.proportions)
        if day_rows is None:
            day_rows = self._laid[day.proportions] = justify_rows(day.proportions, grid.width, grid.row_height, GAP)
        for widths, h in day_rows:
            firsts.append(first)
            tile_rows.append(len(rows))
            rows.append(Row("tiles", d, first, widths, h))
            first += len(widths)

    def count(self, day):
        """« 78 photos », « · 3 originaux sous leur version » when some are hidden."""
        grid = self.grid
        said = plural(day.last - day.first, grid.elements[day.first].kind_word[0])
        if grid.versions:
            under = sum(grid.versions.get(e.id) == UNDER for e in grid.elements[day.first:day.last])
            if under:
                said += f" · {plural(under, 'original', 'originaux')} sous leur version"
        return said

    def tile(self, i, w, h):
        grid = self.grid
        e = grid.elements[i]
        photo = e.element is e  # A photo, or a face (core/naming): its extract.
        image = previews.has_preview(e.element)
        src = (grid.thumb_key.address(e.path, later=True) if photo else grid.picture(e)) if image else ""
        return {"i": i, "w": w, "h": h, "name": e.name, "image": image, "src": src,
                "ext": e.extension.lstrip(".").upper() or "?",
                "checked": e.key in grid.selection(), "checkable": grid.checks,
                "stars": grid.stars(e.path) if photo else 0,
                "caption": getattr(e, "caption", ""),  # A card's (a camera): what it says under its name.
                "version": grid.versions.get(e.id, "") if photo else "",  # Its badge (core/originals).
                "away": bool(photo and grid.away is not None and grid.away(e)),  # Its disk unplugged.
                "current": i == grid.current}

    def press(self, i, modifiers):
        self.grid.press_photo(i, modifiers)

    def open(self, i):
        self.grid.open_large.emit(self.grid.elements[i].element.path)

    def key(self, key, i):
        return self.grid.key_photo(key, i)


class OwnGroups(Photos):
    """Grouped by the source itself (faces, by likeness: GridModel.own_groups)."""

    def grouping(self):
        return self.grid.own_groups


class EpisodesMode(GridMode):
    """A cell per episode (core/episodes): its best photo (core/best), what
    it was, its period and count; a band per year, or part of a crowded one."""

    summarises = True
    displays = frozenset({"grid"})  # A cell is not a photo to see large.
    elsewhere = "Les épisodes se montrent en grille : ouvrez-en un pour voir ses photos"
    checks = False

    def __init__(self, grid) -> None:
        super().__init__(grid)
        self.cells: list = []  # The episode of each element shown.

    def fill(self, members):
        grid = self.grid
        pick = grid.best.picker()
        days, cells, start = [], [], 0
        for band in Episodes.bands(grid.episodes.of(members)):
            n = len(band.episodes)
            cells += band.episodes
            days.append(Day(None, start, start + n, (1.0,) * n, band.title, band.count))
            start += n
        self.cells = cells
        return [pick(c.elements) for c in cells], days

    def lay(self, d, day, rows, firsts, tile_rows):
        """Squares of the photos' size, as many as fit, not stretched."""
        grid = self.grid
        side = grid.row_height
        per = max(1, (grid.width + GAP) // (side + GAP))
        caption = grid.header_height * 3 // 4  # Two lines, by the text's size.
        rows.append(Row("day", d, header=grid.header_height))
        for first in range(day.first, day.last, per):
            firsts.append(first)
            tile_rows.append(len(rows))
            rows.append(Row("cells", d, first, [side] * min(per, day.last - first), side, caption=caption))

    def count(self, day):
        return f"{plural(day.count, 'photo')} · {plural(day.last - day.first, 'épisode')}"

    def door(self, i):
        condition = self.cells[i].condition()
        if condition is None:  # « Sans date »: no period to ask.
            return None
        name = self.name(i)
        return condition, f"{name} · {condition.text}" if name else condition.text

    def holding(self, element):
        """The cell of the episode it is in."""
        return next((i for i, c in enumerate(self.cells) if element in c.elements), -1)

    def name(self, i: int) -> str:
        """What an episode is: its event, else its place, else nothing said
        (the everyday, « Sans date »: their own words)."""
        cell = self.cells[i]
        if cell.kind == DAILY:
            return "Au fil des jours"
        if cell.kind == UNDATED:
            return "Sans date"
        library = self.grid.episodes.library
        if cell.event is not None and (event := library.events.get(cell.event)) is not None:
            return event.name
        if cell.place is not None:
            return library.places.title(cell.place)
        return ""

    def tile(self, i, w, h):
        grid = self.grid
        cell, e = self.cells[i], grid.elements[i]
        image = previews.has_preview(e)
        return {"i": i, "w": w, "h": h, "image": image, "name": e.name,
                "src": grid.thumb_key.address(e.path, later=True) if image else "",
                "ext": e.extension.lstrip(".").upper() or "?",
                "label": self.name(i),
                "caption": f"{short_period(cell)} · {plural(len(cell.elements), 'photo')}",
                "door": cell.condition() is not None, "episode": cell.kind == EPISODE,
                "stars": grid.stars(e.path), "current": i == grid.current}

    def press(self, i, modifiers):
        self.grid.drilled.emit(i)  # A door to its photos (« Sans date »: none, only the current one).

    def open(self, i):
        self.grid.drilled.emit(i)

    def double(self, i):
        """Its first click opened it already."""

    def key(self, key, i):
        return False  # Nothing to check, nothing to trash: a cell is not a photo.


def short_period(cell) -> str:
    """Under a cell, in its year's band: « 11 – 15 févr. », « Sam. 17 févr. », « Janv. – mars »."""
    if cell.kind == DAILY:
        return QUARTERS_SHORT[cell.quarter[1] - 1]
    if cell.kind == UNDATED:
        return "Sans date de prise de vue"
    first, last = cell.days

    def day(d) -> str:
        return "1er" if d.day == 1 else str(d.day)
    if first == last:
        return f"{WEEKDAYS[first.weekday()]} {day(first)} {MONTHS_SHORT[first.month - 1]}"
    if first.month == last.month and first.year == last.year:
        return f"{day(first)} – {day(last)} {MONTHS_SHORT[last.month - 1]}"
    return f"{day(first)} {MONTHS_SHORT[first.month - 1]} – {day(last)} {MONTHS_SHORT[last.month - 1]}"
