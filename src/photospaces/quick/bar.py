"""The bottom bar (docs/06, docs/07, docs/maquette/Actions.html): six verbs,
always in the same order, each a menu headed by what it acts on.

Only the drawing is here: what a menu holds is made by presentation/menus from the
registry, so that another presentation (the Web, a phone) has the same. This
one chooses its icons, and that « Qui, où, quoi » is asked question by
question. The target is settled when the menu opens.
"""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.presentation.actions import EDIT, LOOK, SAY, SHARE, TIDY, ActionSuggester, Verb
from photospaces.presentation.menus import QuestionsMenu, VerbMenu
from photospaces.presentation.targets import Chosen, Shown
from photospaces.presentation.topics import QUESTIONS


class VerbButton(QObject):
    """A verb of the bar."""

    changed = Signal()

    def __init__(self, bar: Bar, verb: Verb, icon: str, menu: type[VerbMenu] = VerbMenu) -> None:
        super().__init__(bar)
        self.page = bar.page
        self.verb = verb
        self._icon = icon
        self.menu_type = menu
        self._shown = False

    @Property(str, constant=True)
    def key(self) -> str:
        return self.verb.key

    @Property(str, constant=True)
    def word(self) -> str:
        return self.verb.word

    @Property(str, constant=True)
    def icon(self) -> str:
        return self._icon

    @Property(bool, notify=changed)
    def shown(self) -> bool:
        """Something of it can be done here, on what is checked, or else on the view."""
        return self._shown

    def update(self, suggester: ActionSuggester, some: bool) -> None:
        shown = suggester.offers(self.verb, Chosen if some else Shown)
        if shown != self._shown:
            self._shown = shown
            self.changed.emit()

    @Slot(result="QVariantList")
    def menu(self) -> list[dict]:
        actions, behind = self.page.actions, self.verb.behind
        made = self.menu_type(self.verb, actions.suggester(behind, QUESTIONS), actions.bar_target(behind))
        return self.page.menus.draw(made.menu(self.page.topic), actions.run)


class Bar(QObject):
    """The verbs, and what the bar says when nothing is checked."""

    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._verbs = [VerbButton(self, LOOK, "eye"), VerbButton(self, SHARE, "share"), VerbButton(self, TIDY, "album"),
                       VerbButton(self, SAY, "person", QuestionsMenu), VerbButton(self, EDIT, "pencil", QuestionsMenu)]
        # The trash asks nothing: a button of its own (BottomBar.qml).
        self._some = False

    @Property("QVariantList", constant=True)
    def verbs(self):
        return self._verbs

    def verb(self, key: str) -> VerbButton:
        return next(v for v in self._verbs if v.key == key)

    def update(self, suggester: ActionSuggester, behind: ActionSuggester) -> None:
        """The actions worked out again (``Actions.ensure``): ``behind``, the
        same on the photos of the faces shown."""
        some = suggester.context.checked > 0
        for button in self._verbs:
            button.update(behind if button.verb.behind else suggester, some)
        self._some = some
        self.changed.emit()

    @Property(bool, notify=changed)
    def some(self) -> bool:
        """Something is designated: checked, or alone on the screen."""
        return self._some

    @Property(str, notify=changed)
    def hint(self) -> str:
        """What checking is for, while nothing is."""
        page = self.page
        if self._some or page.trash_mode:
            return ""
        return page.view.source.checking_hint


__all__ = ["Bar", "VerbButton"]
