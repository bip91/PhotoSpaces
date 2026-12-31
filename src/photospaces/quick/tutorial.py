"""« Premiers gestes » on the page (presentation/lessons): a card that says one thing to do, a
frame around where; it goes on by itself once it is done. Nothing is blocked meanwhile."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from photospaces.core.views import AllSource, View
from photospaces.presentation.lessons import END_TEXT, END_TITLE, LESSONS, Lesson, Seen

DONE_MS = 1400  # « C'est fait », long enough to be read.


class Tutorial(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._todo: list[Lesson] = []  # The one shown first.
        self._count = 0
        self._shown = self._done = False
        self._before = Seen()
        self._undone = self._index = 0
        self._next = QTimer(self, singleShot=True, interval=DONE_MS)
        self._next.timeout.connect(self.forward)
        controller = page.controller
        controller.undo_stack.indexChanged.connect(self._moved)
        for signal in (page.stateChanged, page.searchChanged, page.viewChanged, controller.collections_changed,
                       controller.selection_changed):
            signal.connect(self._look)

    # -- begun, left ----------------------------------------------------------------------------

    def offer(self) -> None:
        """At the very first launch, by itself: nothing opened yet, never seen."""
        if not self.page.library.roots and self.page.settings.value("tutorial/seen") is None:
            self.start()

    @Slot()
    def start(self) -> None:
        page = self.page
        page.settings.setValue("tutorial/seen", "true")
        for side in page.sides:
            side.close()
        page.setTab("photos")
        page.show_as("grid")
        if page.trash_mode or page.query:
            page.search.clear()
            page.set_view(View(AllSource()))
        self._undone, self._index = 0, page.controller.undo_stack.index()
        now = self._seen()
        self._todo = [lesson for lesson in LESSONS if lesson.wanted(now)]
        self._count = len(self._todo)
        self._shown = True
        self._present()

    @Slot()
    def close(self) -> None:
        self._next.stop()
        self._shown = False
        self.changed.emit()

    @Slot()
    def forward(self) -> None:
        """To the next one that can be done."""
        self._next.stop()
        now = self._seen()
        self._todo = self._todo[1:]
        while self._todo and not self._todo[0].possible(now):
            self._todo = self._todo[1:]
        self._present()

    def _present(self) -> None:
        self._done, self._before = False, self._seen()
        self.changed.emit()

    # -- what is done -----------------------------------------------------------------------------

    def _seen(self) -> Seen:
        page = self.page
        return Seen(folders=len(page.library.roots), checked=page.checks.count,
                    albums=frozenset((a.id, len(a.members)) for a in page.library.collections.albums()),
                    searched=frozenset(c.label for c in page.query.criteria),
                    can_undo=page.canUndo, undone=self._undone)

    def _moved(self, index: int) -> None:
        if index < self._index:
            self._undone += 1
        self._index = index
        self._look()

    def _look(self) -> None:
        if self._shown and self._todo and not self._done and self._todo[0].done(self._before, self._seen()):
            self._done = True
            self._next.start()
            self.changed.emit()

    # -- shown ------------------------------------------------------------------------------------

    shown = Property(bool, lambda self: self._shown, notify=changed)
    done = Property(bool, lambda self: self._done, notify=changed)
    ended = Property(bool, lambda self: not self._todo, notify=changed)
    title = Property(str, lambda self: self._todo[0].title if self._todo else END_TITLE, notify=changed)
    text = Property(str, lambda self: self._todo[0].text if self._todo else END_TEXT, notify=changed)
    # The place to frame; « »: none.
    where = Property(str, lambda self: self._todo[0].where if self._shown and self._todo and not self._done else "",
                     notify=changed)

    @Property(str, notify=changed)
    def step(self) -> str:
        return f"Geste {self._count - len(self._todo) + 1} sur {self._count}" if self._todo else ""


__all__ = ["Tutorial"]
