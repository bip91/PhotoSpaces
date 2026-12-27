"""The « Affichage » zone: the size of the text, the size of the photos, the
kind of display. Its own state, kept in the settings; the grid follows it."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from photospaces.core.attributes import grouping_of, groupings
from photospaces.core.best import summed_up
from photospaces.core.displays import DISPLAYS

from .grid import GRID_STEP, HEADER_HEIGHT, MAX_ROW_HEIGHT, MIN_ROW_HEIGHT, ROW_HEIGHT, GridModel
from .style import apply_font_size

FONT_SIZES = (14, 15, 16, 18, 20, 22)
DEFAULT_FONT_SIZE = 16


class Display(QObject):
    fontSizeChanged = Signal()
    changed = Signal()  # The photos' size or the kind of display.
    rowsChanged = Signal()  # The grid was laid out again.

    def __init__(self, settings: QSettings, grid: GridModel, menus, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.grid = grid
        self.menus = menus
        self.page_forgets = lambda: None  # The path of « Les meilleures » goes (the page's drill).
        grid.set_grouping(grouping_of(str(self.settings.value("display/grouping", ""))),
                          summary=self.settings.value("display/summary", False) in (True, "true"))
        self._apply()

    # -- how the photos are grouped (core/attributes.Grouping) -----------------

    @Property(str, notify=changed)
    def grouping(self) -> str:
        """« Par jour »: the button that offers the others."""
        return self.grid.grouping.label

    @Slot(result="QVariantList")
    def groupingMenu(self):
        menus = self.menus
        menus.start()
        items, attribute = [], None
        for g in groupings():
            if g.attribute != attribute:
                attribute = g.attribute
                items.append(menus.heading(f"Regrouper par {g.attribute.label.lower()}"))
            mark = "✓ " if g == self.grid.grouping else ""
            items.append(menus.item(f"{mark}{g.level.name}", lambda g=g: self.set_grouping(g)))
        # « Les meilleures » (docs/maquette/Resume.html): the mosaic button, in words.
        items.append(menus.heading("Montrer"))
        best = self.grid.summarised
        items.append(menus.item(f"{'' if best else '✓ '}Toutes les photos", lambda: self.set_summary(False)))
        items.append(menus.item(f"{'✓ ' if best else ''}Les meilleures, une par mois ou par jour",
                                lambda: self.set_summary(True)))
        return items

    @Property(bool, notify=changed)
    def summary(self) -> bool:
        """« Les meilleures » showing (the mosaic button lit)."""
        return self.grid.summarised

    @Slot()
    def toggleSummary(self) -> None:
        self.set_summary(not self.grid.summarised)

    def set_summary(self, on: bool) -> None:
        """« Les meilleures » or all the photos; by day, it goes to the months
        (nothing finer to sum up a day by)."""
        grouping = self.grid.grouping
        if on and not summed_up(grouping):
            grouping = grouping_of(f"{grouping.attribute.key}/month")
        self.settings.setValue("display/summary", on)
        self.settings.setValue("display/grouping", grouping.key)
        self.page_forgets()
        if self.grid.set_grouping(grouping, summary=on):
            self.rowsChanged.emit()
        self.changed.emit()

    def set_grouping(self, grouping) -> None:
        self.settings.setValue("display/grouping", grouping.key)
        self.page_forgets()
        if self.grid.set_grouping(grouping):
            self.rowsChanged.emit()
        self.changed.emit()

    @Property(int, notify=fontSizeChanged)
    def fontSize(self) -> int:
        return int(self.settings.value("font_size", DEFAULT_FONT_SIZE))

    @Slot(int)
    def changeFontSize(self, step: int) -> None:
        current = self.fontSize
        i = min(range(len(FONT_SIZES)), key=lambda k: abs(FONT_SIZES[k] - current))
        size = FONT_SIZES[max(0, min(len(FONT_SIZES) - 1, i + step))]
        self.settings.setValue("font_size", size)
        self.fontSizeChanged.emit()
        self._apply()
        apply_font_size(size)

    @Property(int, notify=changed)
    def photoSize(self) -> int:
        """Height of a row of photos, in pixels."""
        return self.grid.row_height

    @Property(int, constant=True)
    def photoSizeMin(self) -> int:
        return MIN_ROW_HEIGHT

    @Property(int, constant=True)
    def photoSizeMax(self) -> int:
        return MAX_ROW_HEIGHT

    @Slot(int)
    def setPhotoSize(self, height: int) -> None:
        height = max(MIN_ROW_HEIGHT, min(MAX_ROW_HEIGHT, round(height / GRID_STEP) * GRID_STEP))
        self.settings.setValue("display/photo_size", height)
        self._apply()

    @Slot(int)
    def stepPhotoSize(self, step: int) -> None:
        """Ctrl + wheel, Ctrl + / Ctrl −: one notch bigger or smaller."""
        self.setPhotoSize(self.grid.row_height + step * GRID_STEP)

    def _apply(self) -> None:
        """The rows follow the photos' size and the text's (a day's card)."""
        height = int(self.settings.value("display/photo_size", ROW_HEIGHT))
        header = HEADER_HEIGHT + 2 * (self.fontSize - DEFAULT_FONT_SIZE)
        if self.grid.set_sizes(height, header):
            self.rowsChanged.emit()
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def kinds(self):
        """The kinds of display there are (core/displays.DISPLAYS): the choice
        shows only when there is more than one; one that cannot show now is
        greyed, with its reason."""
        page = self.parent()
        why = page.display_refused if page is not None and hasattr(page, "display_refused") else (lambda k: "")
        kinds = []
        for d in DISPLAYS.values():
            reason = why(d.key)
            kinds.append({"key": d.key, "label": d.label, "enabled": not reason, "tip": reason})
        return kinds

    @Property(str, notify=changed)
    def kind(self) -> str:
        page = self.parent()
        return page.display_kind if page is not None and hasattr(page, "display_kind") else "grid"

    @Slot(str)
    def setKind(self, key: str) -> None:
        page = self.parent()
        if key in DISPLAYS and page is not None:
            page.show_as(key)
