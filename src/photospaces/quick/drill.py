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

    def __init__(self, page, display, parent=None) -> None:
        super().__init__(parent)
        self.page = page  # Its search, its grid.
        self.display = display  # quick/display.Display: the grid grouped as it was, and back.
        self.steps: list[Step] = []
        self.here = ""  # The name of where one is, at the end of the path.
        self.where = None  # The perspective it went down in (« Photos »): another tab's views leave it be.
        self._moving = False  # Going down or back: the search changes by our hand.

    @Property("QVariantList", notify=changed)
    def path(self) -> list[str]:
        """The names of the path, the last where one is; empty at the top."""
        return [s.title for s in self.steps] + [self.here] if self.steps else []

    def down(self, i: int) -> None:
        """The cell ``i`` clicked: all the photos of its episode (« Sans
        date », with no period to ask, is not a door)."""
        page, grid = self.page, self.page.grid
        door = grid.mode.door(i) if 0 <= i < len(grid.elements) and not self.steps else None
        if door is None:
            return
        condition, self.here = door
        self.where = page.perspective
        photo = grid.elements[i]
        self.steps.append(Step("Tous les épisodes", page.query, grid.grouping, grid.summary, condition, photo))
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
        self.display.follow(step.grouping, step.summary)
        self.changed.emit()

    def forget(self) -> bool:
        """Another view, another grouping: the path goes, and what going down
        put in the search with it; the grid as it was at its top. Only in the
        perspective it went down in. True if the search changed (to show again)."""
        page = self.page
        if not self.steps or page.perspective is not self.where:
            return False
        top, periods = self.steps[0], {s.condition for s in self.steps}
        self.steps, self.here = [], ""
        self._moving = True
        try:
            page.query = Query(tuple(c for c in page.query.criteria if c not in periods))
        finally:
            self._moving = False
        self.display.follow(top.grouping, top.summary)
        self.changed.emit()
        return True

    def _show(self, query: Query, grouping: Grouping, summary: bool, keep: Element) -> None:
        page, grid = self.page, self.page.grid
        self._moving = True
        try:
            self.display.prepare(grouping, summary)  # Laid out by the refresh.
            page.set_query(query)
        finally:
            self._moving = False
        found = grid.mode.holding(keep)
        if found >= 0:
            grid.set_current(found)
        self.display.follow(grouping, summary)
        self.changed.emit()
