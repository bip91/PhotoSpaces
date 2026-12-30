"""The checks, as the bottom bar tells them: how many, how many out of the
view; in the trash, what it holds. Checking a whole day from its card,
or saying something of all of it (« C'est Lucie »)."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from photospaces.presentation.targets import Band, Checked
from photospaces.quick.text import number, plural


class Checks(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        # Read anew each time: told once per turn of the event loop, however many signals
        # a gesture sends (measured 2026-12-20: read twelve times a gesture, 30 ms).
        self._soon = QTimer(self)
        self._soon.setSingleShot(True)
        self._soon.setInterval(0)
        self._soon.timeout.connect(self.changed)
        page.stateChanged.connect(self._soon.start)
        page.viewChanged.connect(self._soon.start)

    def soon(self) -> None:
        self._soon.start()

    def _checked(self) -> list:
        return self.page.view.source.checked(self.library, self.page.selection)  # Those still there.

    @Property(int, notify=changed)
    def count(self) -> int:
        return len(self._checked())

    @Property(str, notify=changed)
    def text(self) -> str:
        if self.page.trash_mode:
            return plural(self.library.trash_count(), "élément") + " dans la corbeille"
        checked, actions = tuple(self._checked()), self.page.actions
        if checked:
            return Checked(checked, actions.words()).text
        return actions.bar_target().text if actions.on_screen() is not None else "Rien de coché"

    @Property(str, notify=changed)
    def outsideText(self) -> str:
        if self.page.trash_mode:
            return "Rien n'est détruit avant « Vider »."
        shown = [e.key for e in self.page.grid.members]
        outside = self.page.selection.count_outside(shown)
        return f"dont {number(outside)} hors de cette vue" if outside else ""

    @Property(int, notify=changed)
    def trashCount(self) -> int:
        return self.library.trash_count()

    @Slot(int)
    def toggleDay(self, row: int) -> None:
        grid = self.page.grid
        paths = grid.day_paths(row)
        grid.set_current_in(row)  # Where the person works, as the round mark does.
        selection = self.page.selection
        if all(p in selection for p in paths):
            self.page.controller.uncheck(paths, selection)
        else:
            self.page.controller.check_all(paths, selection)

    @Slot(int, int)
    def sayOfDay(self, row: int, verb: int) -> None:
        """A verb of the band's header (« C'est Lucie »): on all of it, whatever is checked; one undo step."""
        grid = self.page.grid
        verbs = grid.day_verbs(row)
        if verb < len(verbs):
            self.page.actions.run(verbs[verb], Band(
                tuple(grid.day_paths(row)), self.page.actions.words(), grid.days[grid.rows[row].day].title))
