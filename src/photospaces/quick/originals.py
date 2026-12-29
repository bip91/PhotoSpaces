"""Originals under their version, for the page (core/originals): the
version's badge on a tile shows or hides its original, « Montrer » shows
them all (kept in the settings); the page shows the view again when it
changes (``changed``)."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from photospaces.core.originals import Originals

SETTING = "display/originals"
COPIES = "display/copies"


class OriginalsShown(QObject):
    changed = Signal()

    def __init__(self, library, settings: QSettings, grid, parent=None) -> None:
        super().__init__(parent)
        self.settings, self.grid = settings, grid
        self.originals = Originals(library)
        self.originals.all = settings.value(SETTING, False) in (True, "true")
        self.originals.all_copies = settings.value(COPIES, False) in (True, "true")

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

    @Slot(int)
    def toggleCopies(self, i: int) -> None:
        """« ×2 » on the photo shown at ``i``: its other copies beside it, or not."""
        element = self.grid.element(i)
        if element is not None and self.originals.toggle_copies(element):
            self.grid.set_current(i)
            self.changed.emit()

    @Slot(int, result=str)
    def where(self, i: int) -> str:
        """Where the copies of the photo shown at ``i`` are, for its badge."""
        element = self.grid.element(i)
        others = self.others(element) if element is not None else []
        return "Le même fichier aussi dans :\n" + "\n".join(f"{folder} ({disk})" for disk, folder in others)

    def others(self, element) -> list[tuple[str, str]]:
        """The other copies of a file: (disk, folder)."""
        library = self.originals.library
        return [(library.disk_name(e), str(e.path.parent))
                for e in library.copies().get(element.id, ()) if e is not element and e.id != element.id]

    @property
    def all_copies(self) -> bool:
        return self.originals.all_copies

    def set_all_copies(self, on: bool) -> None:
        self.originals.all_copies = on
        self.originals.shown.clear()
        self.settings.setValue(COPIES, on)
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
