"""What an outside assistant proposes to do (mcp/mailbox), on a card: the gesture and the
photos, checked here again, in our words, never the assistant's. Nothing before « Oui »;
then one operation, by an agent in the journal, one step of « Annuler »."""

from __future__ import annotations

from typing import NamedTuple

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from photospaces.core import Query, View
from photospaces.core.catalogue import Catalogue, Gesture
from photospaces.core.parameters import Among
from photospaces.core.views import GivenSource
from photospaces.mcp.mailbox import CLOSED, DOING, DONE, FAILED, GESTURES, NOTHING, REFUSED, Mailbox, Proposed
from photospaces.mcp.permission import KEY, PROPOSE, permission

from .text import plural

EVERY_MS = 1000


class _Waiting(NamedTuple):
    proposed: Proposed
    gesture: Gesture
    args: tuple
    text: str  # Localiser « Granville ».


class Proposals(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.waiting: _Waiting | None = None
        path = page.library.engine.universe_path
        self.mailbox = Mailbox(path.parent) if str(path) != ":memory:" else None
        self._timer = QTimer(self, interval=EVERY_MS)
        self._timer.timeout.connect(self.look)
        for said in (page.controller.content_changed, page.controller.records_changed,
                     page.controller.collections_changed):
            said.connect(self._follow)
        if self.mailbox is not None:
            self.mailbox.clear()
        self.follow_permission()

    @property
    def _allowed(self) -> bool:
        return permission(self.page.library.engine.meta(KEY)).allows(PROPOSE)

    def follow_permission(self) -> None:
        """Looked at only while the person allows it; taken back, what waits is refused."""
        if self.mailbox is not None and self._allowed:
            self._timer.start()
        else:
            self._timer.stop()
            self._answer(REFUSED)

    def stop(self) -> None:
        self._timer.stop()
        self._answer(CLOSED)

    # -- what is proposed --------------------------------------------------------------------

    @Slot()
    def look(self) -> None:
        if self.waiting is not None or (proposed := self.mailbox.take()) is None:
            return
        try:
            self.waiting = self._read(proposed)
        except (ValueError, TypeError, AttributeError):
            self.mailbox.answer(proposed.id, FAILED)
            return
        self.changed.emit()

    def _read(self, proposed: Proposed) -> _Waiting:
        """Checked as if anything could be written in the file."""
        library = self.page.library
        if proposed.gesture not in GESTURES:
            raise ValueError(proposed.gesture)
        gesture = Catalogue(library).get(proposed.gesture)
        args = gesture.read(library, proposed.given)
        if not library.elements_of(proposed.objects):
            raise ValueError("no photo")
        said = [dict(p.values(library))[a] if isinstance(p, Among) else a for p, a in zip(gesture.verb.takes, args)]
        return _Waiting(proposed, gesture, args, f"{gesture.verb.label} « {', '.join(map(str, said))} »")

    def _elements(self) -> list:
        """Its photos still there."""
        return self.page.library.elements_of(self.waiting.proposed.objects) if self.waiting is not None else []

    def _follow(self) -> None:
        if self.waiting is not None:
            self.changed.emit()  # Their number.

    def _answer(self, state: str) -> bool:
        if self.waiting is None:
            return False
        waiting, self.waiting = self.waiting, None
        held = self.mailbox.answer(waiting.proposed.id, state)
        self.changed.emit()
        return held

    # -- the card ----------------------------------------------------------------------------

    @Property(bool, notify=changed)
    def shown(self) -> bool:
        return self.waiting is not None

    @Property(str, notify=changed)
    def text(self) -> str:
        return f"Un assistant propose : {self.waiting.text}" if self.waiting is not None else ""

    @Property(str, notify=changed)
    def detail(self) -> str:
        if self.waiting is None:
            return ""
        return (f"Sur {plural(len(self._elements()), 'photo')} : {self.waiting.proposed.subject}.\n"
                "Rien n'est fait sans votre accord, et « Annuler » revient en arrière.")

    @Property(str, notify=changed)
    def yes(self) -> str:
        n = len(self._elements())
        return "" if not n else f"Oui, sur ces {plural(n, 'photo')}" if n > 1 else "Oui, sur cette photo"

    @Property(str, notify=changed)
    def look_at(self) -> str:
        n = len(self._elements())
        return "" if not n else "Voir ces photos" if n > 1 else "Voir cette photo"

    @Slot()
    def see(self) -> None:
        if self.waiting is None:
            return
        page = self.page
        page.setTab("photos")
        page.query = Query()
        page.set_view(View(GivenSource(self.waiting.proposed.objects, "Proposées par l'assistant")))

    @Slot()
    def accept(self) -> None:
        if not self.yes or not self._allowed:
            return
        waiting, library = self.waiting, self.page.library
        try:
            args = waiting.gesture.read(library, waiting.proposed.given)  # The album may be gone since.
        except ValueError as why:
            self._answer(FAILED)
            self.page.questions.tell("Assistant extérieur", "Cela ne peut plus être fait.", str(why))
            return
        if not self._answer(DOING):  # Said before it is done: never twice.
            return
        before, came = library.engine.last_operation(), FAILED
        try:
            with library.engine.on_behalf("agent"):
                self.page.controller.do_on(waiting.gesture.verb, list(waiting.proposed.objects), *args)
            came = DONE if library.engine.last_operation() != before else NOTHING
        finally:
            self.mailbox.finish(waiting.proposed.id, came)

    @Slot()
    def dismiss(self) -> None:
        self._answer(REFUSED)
