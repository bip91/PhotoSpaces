"""The strip under the big view (docs/maquette/VueEnGrand.html): the whole
sequence in small, the grid's marks (checked, the one shown), a day's
name before its first photo. A list model, not a list of maps: a sequence
can hold 50 000 photos, and a check redraws only its marks.
"""

from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt

from photospaces.core.elements import Element, is_decodable
from photospaces.quick.text import MONTHS

IMAGE, CHECKED, DAY, PATH = range(Qt.ItemDataRole.UserRole + 1, Qt.ItemDataRole.UserRole + 5)


def day_label(element: Element) -> str:
    """« 15 AOÛT »: the day before its first photo in the strip."""
    return f"{element.date.day} {MONTHS[element.date.month - 1]}".upper()


class StripModel(QAbstractListModel):
    def __init__(self, keys, checked, parent=None) -> None:
        super().__init__(parent)
        self.keys = keys  # Path → thumbnail key (quick/providers.ThumbKeys).
        self.checked = checked  # Path → checked?
        self.elements: list[Element] = []
        self._days: list[str] = []

    def set_elements(self, elements) -> None:
        self.beginResetModel()
        self.elements = list(elements)
        days, last = [], None
        for e in self.elements:
            day = e.day
            days.append(day_label(e) if day != last else "")
            last = day
        self._days = days
        self.endResetModel()

    def marks_changed(self) -> None:
        if self.elements:
            self.dataChanged.emit(self.index(0), self.index(len(self.elements) - 1), [CHECKED])

    def images_changed(self) -> None:
        """A recipe changed: the thumbnails asked again (a new address for the edited one)."""
        if self.elements:
            self.dataChanged.emit(self.index(0), self.index(len(self.elements) - 1), [IMAGE])

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802  Qt's name.
        return 0 if parent.isValid() else len(self.elements)

    def roleNames(self):  # noqa: N802
        return {IMAGE: QByteArray(b"image"), CHECKED: QByteArray(b"checked"),
                DAY: QByteArray(b"day"), PATH: QByteArray(b"path")}

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self.elements):
            return None
        element = self.elements[index.row()]
        if role == IMAGE:
            return self.keys.address(element.path) if is_decodable(element.path) else ""
        if role == CHECKED:
            return self.checked(element.path)
        if role == DAY:
            return self._days[index.row()]
        if role == PATH:
            return str(element.path)
        return None
