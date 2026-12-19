"""Actions as objects a button is given (core.actions, docs/05).

A button no longer knows what it does: it is given an ``ActionItem``
(``actions.item("trash")``) and shows its word, icon and tooltip, whether it
is offered here (``shown``) and whether it can be done now (``enabled``, or
its ``reason`` in the tooltip). ``trigger()`` runs it on the checked photos,
``triggerOn(i)`` on one photo of the grid (its bar, its « … » menu).

The states follow the page's (``stateChanged``, ``viewChanged``): one
``ActionSuggester`` decides them all, as for the action line and the menus.
"""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core.actions import ACTIONS, ActionSpec, Invocation, Target


class ActionItem(QObject):
    changed = Signal()

    def __init__(self, actions: Actions, spec: ActionSpec) -> None:
        super().__init__(actions)  # Owned here, never by QML's collector.
        self._actions = actions
        self.spec = spec
        self._shown = True
        self._reason = ""

    def _set(self, shown: bool, reason: str) -> None:
        if (shown, reason) != (self._shown, self._reason):
            self._shown, self._reason = shown, reason
            self.changed.emit()

    @Property(str, constant=True)
    def key(self) -> str:
        return self.spec.id

    @Property(str, constant=True)
    def name(self) -> str:
        return self.spec.name

    @Property(str, constant=True)
    def word(self) -> str:
        return self.spec.word or self.spec.name

    @Property(str, constant=True)
    def icon(self) -> str:
        return self.spec.icon

    @Property(bool, notify=changed)
    def shown(self) -> bool:
        return self._shown

    @Property(bool, notify=changed)
    def enabled(self) -> bool:
        return self._shown and not self._reason

    @Property(str, notify=changed)
    def reason(self) -> str:
        return self._reason

    @Property(str, notify=changed)
    def tip(self) -> str:
        tip = self.spec.tip or self.spec.name
        return f"{tip} : {self._reason}" if self._reason else tip

    @Slot()
    def trigger(self) -> None:
        """On the checked photos; refused when it cannot be done now."""
        if self.enabled:
            self._actions.page.run_action(self._actions.invocation(self.spec))

    @Slot(int)
    def triggerOn(self, i: int) -> None:
        """On photo ``i`` of the grid, whatever the checks."""
        page = self._actions.page
        element = page.grid.element(i)
        if element is not None:
            page.run_action(self._actions.invocation(self.spec), Target((element.path,), one=True))


class Actions(QObject):
    """Every action as an ``ActionItem``, kept up to date with the page."""

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._items = {spec.id: ActionItem(self, spec) for spec in ACTIONS}
        page.stateChanged.connect(self.refresh)
        page.viewChanged.connect(self.refresh)

    @Slot(str, result=QObject)
    def item(self, key: str) -> ActionItem | None:
        return self._items.get(key)

    def invocation(self, spec: ActionSpec) -> Invocation:
        """What a button invokes: the action, with its only choice if it has one
        (« Retirer de l'album » means from the album shown)."""
        if spec.values is not None:
            choices = spec.values(self.page.action_suggester().context)
            if len(choices) == 1:
                return Invocation(spec.id, *choices[0])
        return Invocation(spec.id, "", spec.name)

    def refresh(self) -> None:
        suggester = self.page.action_suggester()
        for item in self._items.values():
            shown = suggester.relevant(item.spec) or suggester.relevant(item.spec, "photo")
            item._set(shown, suggester.blocked(item.spec) if shown else "")

