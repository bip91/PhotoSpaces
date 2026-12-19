"""« Que faire ? »: write the action instead of looking for its button.

Three ways to the same actions (``core.actions.ACTIONS``):
- the line, with completion: « album mam » → « Ajouter à « Pour Mamie » »;
- « Répéter »: the last action again, on the photos checked now; its
  arrow lists the other recent ones, which also come first in the list
  when the line is empty;
- « Autres ▾ » (all the actions), a menu by theme, for those who'd rather
  not type.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QMenu, QToolButton, QWidget

from photospaces.core.actions import ActionSuggester

from . import icons, style
from .suggestions import SuggestionList


class ActionLine(QWidget):
    run = Signal(object)  # Invocation

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.suggester_provider = None  # () -> ActionSuggester
        self._popup: SuggestionList | None = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.input = QLineEdit()
        self.input.setObjectName("actionInput")
        self.input.setPlaceholderText("Que faire ? Tapez : album, corbeille, grand…")
        self.input.setMinimumWidth(250)  # Takes the room there is: its hint must be read whole.
        self.input.setMinimumHeight(36)
        self.input.setClearButtonEnabled(False)
        self.input.textEdited.connect(lambda text: self._update(text))
        self.input.returnPressed.connect(self._run_current)
        self.input.installEventFilter(self)
        layout.addWidget(self.input, 1)

        # « Toutes les actions »: the menu is filled here, its button (« Autres »)
        # sits with the icons of the bar.
        self.menu = QMenu(self)
        self.menu.aboutToShow.connect(self._fill_menu)

        # Do the last action again, on the photos checked now; its arrow
        # lists the other recent actions.
        self.repeat_button = QToolButton()
        self.repeat_button.setObjectName("repeat")
        self.repeat_button.setIcon(icons.make_icon(icons.repeat, style.TEXT, 22))
        self.repeat_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.repeat_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.repeat_menu = QMenu(self.repeat_button)
        self.repeat_menu.aboutToShow.connect(self._fill_repeat_menu)
        self.repeat_button.setMenu(self.repeat_menu)
        self.repeat_button.clicked.connect(self._repeat_last)
        self.repeat_button.setMinimumWidth(150)  # Its text shortens to fit; never widens the window.
        self.repeat_button.setMaximumWidth(340)
        layout.addWidget(self.repeat_button)
        self._repeat_text = "Répéter"
        self._last = None
        self.refresh()

    # -- repeat ---------------------------------------------------------------

    def refresh(self) -> None:
        """« Répéter : <the last action> », possible or greyed with its reason."""
        suggester = self._suggester()
        recent = suggester.recent(1) if suggester else []
        self._last = recent[0] if recent else None
        button = self.repeat_button
        if self._last is None:
            self._set_repeat_text("Répéter")
            button.setToolTip("Rien à répéter pour l'instant : chaque action faite ici "
                              "pourra être refaite sur d'autres photos cochées.")
            button.setEnabled(False)
            return
        self._set_repeat_text(f"Répéter : {self._last.text}")
        button.setToolTip(f"{self._last.text}, avec les photos cochées maintenant"
                          if self._last.enabled else f"{self._last.text} : {self._last.detail}")
        button.setEnabled(True)  # The arrow stays usable even if the last one is not.

    def _set_repeat_text(self, text: str) -> None:
        self._repeat_text = text
        self._elide_repeat()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._elide_repeat()

    def _elide_repeat(self) -> None:
        button = self.repeat_button
        spacing = self.layout().spacing()
        room = (self.width() - self.input.width() - spacing
                - button.iconSize().width() - 60)  # Icon, arrow and padding.
        room = min(room, button.fontMetrics().horizontalAdvance(self._repeat_text) + 16)
        button.setText(button.fontMetrics().elidedText(self._repeat_text, Qt.TextElideMode.ElideRight,
                                                       max(room, 60)))
        button.setMaximumWidth(max(150, room + button.iconSize().width() + 60))

    def _repeat_last(self) -> None:
        if self._last is not None and self._last.enabled:
            self.run.emit(self._last.invocation)

    def _fill_repeat_menu(self) -> None:
        self.repeat_menu.clear()
        suggester = self._suggester()
        heading = self.repeat_menu.addAction("Répéter, avec les photos cochées :")
        heading.setEnabled(False)
        for suggestion in suggester.recent(8) if suggester else []:
            text = suggestion.text if suggestion.enabled else f"{suggestion.text}  ({suggestion.detail})"
            action = self.repeat_menu.addAction(text)
            action.setEnabled(suggestion.enabled)
            action.triggered.connect(lambda _=False, i=suggestion.invocation: self.run.emit(i))

    # -- the menu --------------------------------------------------------------

    def _fill_menu(self) -> None:
        from photospaces.core.actions import find

        self.menu.clear()
        suggester = self._suggester()
        if suggester is None:
            return
        group, sub = None, None
        for suggestion in suggester.all():
            spec = find(suggestion.spec_id)
            if spec.group != group:  # A heading per theme (section titles don't show everywhere).
                if group is not None:
                    self.menu.addSeparator()
                group = spec.group
                heading = self.menu.addAction(group)
                heading.setEnabled(False)
            target = self.menu
            if spec.values is not None and spec.id == "album_add":  # A long list: its own menu.
                if sub is None:
                    sub = self.menu.addMenu(spec.name)
                target = sub
            text = suggestion.text if suggestion.enabled else f"{suggestion.text}  ({suggestion.detail})"
            action = target.addAction(text)
            action.setEnabled(suggestion.enabled)
            action.triggered.connect(lambda _=False, i=suggestion.invocation: self.run.emit(i))

    # -- typing ---------------------------------------------------------------

    def _suggester(self) -> ActionSuggester | None:
        return self.suggester_provider() if self.suggester_provider else None

    def popup(self) -> SuggestionList:
        if self._popup is None:
            self._popup = SuggestionList(self.window())
            self._popup.chosen.connect(self._choose)
        return self._popup

    def _update(self, text: str, force: bool = False) -> None:
        suggester = self._suggester()
        if suggester is None or not (text.strip() or force):
            if self._popup is not None:
                self._popup.hide()
            return
        window = self.window()
        top_left = self.input.mapTo(window, QPoint(0, 0))
        rect = QRect(top_left, self.input.size())
        self.popup().show_suggestions(suggester.suggest(text), rect, above=True)

    def _choose(self, suggestion) -> None:
        if not suggestion.enabled:
            return  # Greyed: its reason is written beside it.
        self.input.clear()
        if self._popup is not None:
            self._popup.hide()
        self.run.emit(suggestion.invocation)

    def _run_current(self) -> None:
        popup = self._popup
        if popup is not None and popup.isVisible():
            suggestion = popup.current_suggestion()
            if suggestion is not None:
                self._choose(suggestion)

    def eventFilter(self, watched, event) -> bool:
        if watched is self.input:
            popup = self._popup
            shown = popup is not None and popup.isVisible()
            if event.type() == QEvent.Type.KeyPress:
                key = event.key()
                if shown and key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                    popup.move_current(1 if key == Qt.Key.Key_Down else -1)
                    return True
                if not shown and key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                    self._update(self.input.text(), force=True)
                    return True
                if key == Qt.Key.Key_Escape and shown:
                    popup.hide()
                    return True
            elif event.type() == QEvent.Type.MouseButtonPress and not shown:
                QTimer.singleShot(0, lambda: self._update(self.input.text(), force=True))
            elif event.type() == QEvent.Type.FocusOut and shown:
                popup.hide()
        return super().eventFilter(watched, event)
