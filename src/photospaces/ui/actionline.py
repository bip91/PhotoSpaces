"""« Que faire ? »: write the action instead of looking for its button.

Three ways to the same actions (``core.actions.ACTIONS``):
- the line, with completion: « album mam » → « Ajouter à « Pour Mamie » »;
- the most recent actions, as quick buttons beside it, and first in the
  list when the line is empty;
- « Toutes les actions », a menu by theme, for those who'd rather not type.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QWidget

from photospaces.core.actions import ActionSuggester

from .suggestions import SuggestionList

QUICK = 3  # Recent actions shown as buttons.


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
        self.input.setMinimumWidth(220)
        self.input.setMaximumWidth(420)
        self.input.setClearButtonEnabled(False)
        self.input.textEdited.connect(lambda text: self._update(text))
        self.input.returnPressed.connect(self._run_current)
        self.input.installEventFilter(self)
        layout.addWidget(self.input, 2)

        self.menu_button = QPushButton("Toutes les actions")
        self.menu_button.setObjectName("menuButton")
        self.menu = QMenu(self.menu_button)
        self.menu.aboutToShow.connect(self._fill_menu)
        self.menu_button.setMenu(self.menu)
        layout.addWidget(self.menu_button)

        self.recent_label = QLabel("Récemment :")
        self.recent_label.setObjectName("muted")
        layout.addWidget(self.recent_label)
        self.quick_buttons: list[QPushButton] = []
        for _ in range(QUICK):
            button = QPushButton()
            button.setObjectName("small")
            button.invocation = None
            button.clicked.connect(lambda _=False, b=button: b.invocation and self.run.emit(b.invocation))
            button.hide()
            layout.addWidget(button)
            self.quick_buttons.append(button)
        self.recent_label.hide()
        layout.addStretch(1)
        self._recent: list = []

    # -- quick buttons --------------------------------------------------------

    def refresh(self) -> None:
        """The recent actions as buttons, possible ones only."""
        suggester = self._suggester()
        recent = [s for s in suggester.recent(QUICK)] if suggester else []
        for button, suggestion in zip(self.quick_buttons, recent + [None] * QUICK):
            button.invocation = suggestion.invocation if suggestion is not None else None
            if suggestion is None:
                continue
            button.setText(_short(suggestion.text))
            button.setToolTip(suggestion.text if suggestion.enabled
                              else f"{suggestion.text} : {suggestion.detail}")
            button.setEnabled(suggestion.enabled)
        self._recent = recent
        self._fit()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        """As many quick buttons as there is room for: they never widen the window."""
        spacing = self.layout().spacing()
        room = (self.width() - self.input.minimumWidth() - self.menu_button.sizeHint().width()
                - self.recent_label.sizeHint().width() - 3 * spacing)
        shown = 0
        for i, button in enumerate(self.quick_buttons):
            wanted = button.sizeHint().width() + spacing
            fits = i < len(self._recent) and wanted <= room
            if fits:
                room -= wanted
                shown += 1
            if button.isVisible() != fits:
                button.setVisible(fits)
        self.recent_label.setVisible(shown > 0)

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


def _short(text: str, limit: int = 26) -> str:
    return text if len(text) <= limit else text[:limit - 1] + "…"
