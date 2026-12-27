"""The episodes (docs/maquette/Resume.html): opening one by its cell, and
back by the path above the grid.

A click on an episode's cell shows all its photos, the grid as usual, by
day, its photo the current one. It puts the episode's period in the search
bar (« Date : 11 – 15 février 2024 ») and remembers how the grid was: the
path (« ‹ Tous les épisodes › Voyage en Espagne »), Escape or the
condition's cross go back, onto the cell one came from. Nothing of it is
kept in the settings: the person's own grouping stays as chosen."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core.attributes import Grouping, by_day
from photospaces.core.elements import Element
from photospaces.core import Query


@dataclass
class Step:
    """How the grid was before going down: the way back to it."""

    title: str  # Its name in the path (« Tous les épisodes »).
    query: Query
    grouping: Grouping
    summary: bool
    condition: object  # What going down added to the search.
    keep: Element  # The photo of the cell clicked: the current one, back there.


class Drill(QObject):
    changed = Signal()

    def __init__(self, page, parent=None) -> None:
        super().__init__(parent)
        self.page = page
        self.steps: list[Step] = []
        self.here = ""  # The name of where one is, at the end of the path.
        self._moving = False  # Going down or back: the search changes by our hand.

    @Property("QVariantList", notify=changed)
    def path(self) -> list[str]:
        """The names of the path, the last where one is; empty at the top."""
        return [s.title for s in self.steps] + [self.here] if self.steps else []

    def down(self, i: int) -> None:
        """The cell ``i`` clicked: all the photos of its episode (« Sans
        date », with no period to ask, is not a door)."""
        page, grid = self.page, self.page.grid
        if not 0 <= i < len(grid.cells) or self.steps:
            return
        cell, photo = grid.cells[i], grid.elements[i]
        condition = cell.condition()
        if condition is None:
            return
        self.steps.append(Step("Tous les épisodes", page.query, grid.grouping, grid.summary, condition, photo))
        name = grid.cell_name(i)
        self.here = f"{name} · {condition.text}" if name else condition.text
        kept = tuple(c for c in page.query.criteria if c.attribute != condition.attribute)
        self._show(Query(kept).add(condition), by_day(), False, photo)

    @Slot(int)
    def back(self, k: int) -> None:
        """Back to the step ``k`` of the path (0: the top)."""
        if not 0 <= k < len(self.steps):
            return
        step = self.steps[k]
        self.here = step.title
        del self.steps[k:]
        self._show(step.query, step.grouping, step.summary, step.keep)

    @Slot()
    def up(self) -> bool:
        """Escape: one level up, if one went down."""
        if not self.steps:
            return False
        self.back(len(self.steps) - 1)
        return True

    def follow(self) -> None:
        """The search changed otherwise (a condition's cross): back to the
        deepest step whose condition is still asked."""
        if self._moving or not self.steps:
            return
        criteria = self.page.query.criteria
        gone = next((k for k, s in enumerate(self.steps) if s.condition not in criteria), None)
        if gone is None:
            return
        step = self.steps[gone]
        self.here = step.title
        del self.steps[gone:]
        grid = self.page.grid
        if grid.set_grouping(step.grouping, step.summary):
            self.page.display.changed.emit()
        self.changed.emit()

    def forget(self) -> None:
        """Another view: the path goes, the grid as it was at its top."""
        if not self.steps:
            return
        top = self.steps[0]
        self.steps, self.here = [], ""
        if self.page.grid.set_grouping(top.grouping, top.summary):
            self.page.display.changed.emit()
        self.changed.emit()

    def _show(self, query: Query, grouping: Grouping, summary: bool, keep: Element) -> None:
        page, grid = self.page, self.page.grid
        self._moving = True
        try:
            grid.grouping, grid.summary = grouping, summary  # Laid out by the refresh.
            page.set_query(query)
        finally:
            self._moving = False
        found = grid._find(keep)
        if found < 0:  # The episodes: the cell holding it.
            found = next((i for i, c in enumerate(grid.cells) if keep in c.elements), -1)
        if found >= 0:
            grid.set_current(found)
        page.display.changed.emit()
        self.changed.emit()
