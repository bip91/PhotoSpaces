"""The list of suggestions under the search field, while typing.

A plain child of the window, not a popup window: the typing field keeps the
keyboard, and a click on a suggestion does not take it away either.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate

from photospaces.core.suggest import Suggestion

from . import style
from .text import number

ROW_HEIGHT = 38
MAX_ROWS = 9
SUGGESTION_ROLE = Qt.ItemDataRole.UserRole + 1


class _Delegate(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:
        return QSize(option.rect.width(), ROW_HEIGHT)

    def paint(self, painter: QPainter, option, index) -> None:
        suggestion = index.data(SUGGESTION_ROLE)
        if not isinstance(suggestion, Suggestion):
            self._paint_action(painter, option, suggestion)
            return
        painter.save()
        rect = option.rect
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(rect, QColor(style.ACCENT_LIGHT))
        text_rect = rect.adjusted(14, 0, -14, 0)

        # A value: how many photos it keeps. A kind of filter: nothing here,
        # its number of values is in the detail.
        if suggestion.criterion is None:
            count = "›"
        else:  # A rule is not counted (its count would be a whole search).
            count = number(suggestion.count) if suggestion.count is not None else ""
        painter.setPen(QColor(style.MUTED))
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, count)
        right = text_rect.right() - painter.fontMetrics().horizontalAdvance(count) - 16

        font = QFont(painter.font())
        if suggestion.criterion is not None:
            family = suggestion.criterion.family.value
            colour = style.FAMILY_COLOURS.get(family, ("", style.TEXT))[1]
            font.setWeight(QFont.Weight.Medium)
        else:
            colour = style.TEXT
            font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(colour))
        label = suggestion.text
        width = right - text_rect.left()
        label = painter.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight, width)
        painter.drawText(QRect(text_rect.left(), rect.top(), width, rect.height()),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)
        used = painter.fontMetrics().horizontalAdvance(label)

        if suggestion.detail and used + 40 < width:
            painter.setFont(option.font)
            painter.setPen(QColor(style.MUTED))
            detail = suggestion.detail if suggestion.criterion is None else f"dans {suggestion.detail}"
            detail = painter.fontMetrics().elidedText(
                detail, Qt.TextElideMode.ElideRight, width - used - 12)
            painter.drawText(QRect(text_rect.left() + used + 12, rect.top(), width - used - 12,
                                   rect.height()),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, detail)
        painter.restore()


    def _paint_action(self, painter: QPainter, option, suggestion) -> None:
        """An action: its text, greyed with the reason when not possible now."""
        painter.save()
        rect = option.rect
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(rect, QColor(style.ACCENT_LIGHT))
        text_rect = rect.adjusted(14, 0, -14, 0)
        font = QFont(painter.font())
        font.setWeight(QFont.Weight.Medium if suggestion.enabled else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor(style.TEXT if suggestion.enabled else style.MUTED))
        width = text_rect.width()
        label = painter.fontMetrics().elidedText(suggestion.text, Qt.TextElideMode.ElideRight, width)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)
        used = painter.fontMetrics().horizontalAdvance(label)
        if suggestion.detail and used + 40 < width:
            painter.setFont(option.font)
            painter.setPen(QColor(style.MUTED))
            detail = painter.fontMetrics().elidedText(
                suggestion.detail, Qt.TextElideMode.ElideRight, width - used - 16)
            painter.drawText(text_rect.adjusted(used + 16, 0, 0, 0),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, detail)
        painter.restore()


class SuggestionList(QListWidget):
    chosen = Signal(object)  # Suggestion

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.setObjectName("suggestions")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # The typing field keeps the keyboard.
        self.setItemDelegate(_Delegate(self))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.itemClicked.connect(self._clicked)
        self.itemEntered.connect(lambda item: self.setCurrentItem(item))
        self.hide()

    def show_suggestions(self, suggestions: list, under: QRect, above: bool = False) -> None:
        """``under``: the typing box, in the parent's coordinates; the list
        opens below it, or above it (``above``: the bar at the bottom)."""
        self.clear()
        if not suggestions:
            self.hide()
            return
        for suggestion in suggestions:
            item = QListWidgetItem(suggestion.text)
            item.setData(SUGGESTION_ROLE, suggestion)
            self.addItem(item)
        self.setCurrentRow(0)
        rows = min(len(suggestions), MAX_ROWS)
        width = max(under.width() // 2, 420)
        height = rows * ROW_HEIGHT + 2 * self.frameWidth() + 8
        top = under.top() - 4 - height if above else under.bottom() + 4
        self.setGeometry(under.left(), top, max(min(width, under.width()), 420), height)
        self.show()
        self.raise_()

    def move_current(self, step: int) -> None:
        if self.count():
            self.setCurrentRow((self.currentRow() + step) % self.count())

    def current_suggestion(self) -> Suggestion | None:
        item = self.currentItem()
        return item.data(SUGGESTION_ROLE) if item is not None else None

    def _clicked(self, item: QListWidgetItem) -> None:
        self.chosen.emit(item.data(SUGGESTION_ROLE))
