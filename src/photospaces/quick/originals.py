"""Originals under their version, for the page (core/originals): the
version's badge on a tile shows or hides its original, « Montrer » shows
them all (kept in the settings); the page shows the view again when it
changes (``changed``)."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from photospaces.core.originals import Originals

SETTING = "display/originals"


class OriginalsShown(QObject):
    changed = Signal()

    def __init__(self, library, settings: QSettings, grid, parent=None) -> None:
        super().__init__(parent)
        self.settings, self.grid = settings, grid
        self.originals = Originals(library)
        self.originals.all = settings.value(SETTING, False) in (True, "true")

    def apply(self, elements):
        """The view's elements without the originals hidden, and the badges."""
        return self.originals.apply(elements)

    @Slot(int)
    def toggle(self, i: int) -> None:
        """The badge of the version shown at ``i``: its original beside it, or not."""
        version = self.grid.element(i)
        if version is not None and self.originals.toggle(version):
            self.grid.set_current(i)  # The version stays the current photo, its original beside it.
            self.changed.emit()

    @Property(bool, notify=changed)
    def all(self) -> bool:
        return self.originals.all

    def set_all(self, on: bool) -> None:
        if on == self.originals.all:
            return
        self.originals.all = on
        self.originals.shown.clear()
        self.settings.setValue(SETTING, on)
        self.changed.emit()
