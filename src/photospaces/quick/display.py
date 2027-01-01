"""The « Affichage » zone: the size of the text, the size of the photos, the
kind of display. Its own state, kept in the settings; the grid follows it."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from photospaces.core.attributes import grouping_of, groupings

from .grid import GRID_STEP, HEADER_HEIGHT, MAX_ROW_HEIGHT, MIN_ROW_HEIGHT, ROW_HEIGHT, GridModel
from .style import apply_font_size

FONT_SIZES = (14, 15, 16, 18, 20, 22)
DEFAULT_FONT_SIZE = 16


class Display(QObject):
    fontSizeChanged = Signal()
    changed = Signal()  # The photos' size or the kind of display.
    rowsChanged = Signal()  # The grid was laid out again.
    regrouping = Signal()  # The person regroups or asks the episodes: the way back from an episode goes.

    def __init__(self, settings: QSettings, grid: GridModel, menus, originals, page) -> None:
        super().__init__(page)
        self.page = page  # quick/page.MainPage: the display shown, and why another cannot be.
        self.settings = settings
        self.grid = grid
        self.menus = menus
        self.originals = originals  # quick/originals.OriginalsShown: « Les originaux des versions ».
        grid.set_grouping(grouping_of(str(self.settings.value("display/grouping", ""))),
                          summary=self.settings.value("display/summary", False) in (True, "true"))
        self._apply()
        page.theme.changed.connect(self._apply)  # Its titles take more or less room.

    # -- how the photos are grouped (core/attributes.Grouping) -----------------

    @Property(str, notify=changed)
    def grouping(self) -> str:
        """« Par jour »: the button that offers the others (« Épisodes » while they show)."""
        return "Épisodes" if self.grid.summarised else self.grid.grouping.label

    @Slot(result="QVariantList")
    def groupingMenu(self):
        menus = self.menus
        menus.start()
        items, attribute = [], None
        best = self.grid.summarised
        for g in groupings():
            if g.attribute != attribute:
                attribute = g.attribute
                items.append(menus.heading(f"Regrouper par {g.attribute.label.lower()}"))
            mark = "✓ " if g == self.grid.grouping and not best else ""
            items.append(menus.item(f"{mark}{g.level.name}", lambda g=g: self.set_grouping(g)))
        # The episodes (docs/maquette/Resume.html): the mosaic button, in words.
        items.append(menus.heading("Montrer"))
        items.append(menus.item(f"{'' if best else '✓ '}Toutes les photos", lambda: self.set_summary(False)))
        items.append(menus.item(f"{'✓ ' if best else ''}Les épisodes, une case par voyage, fête, sortie",
                                lambda: self.set_summary(True)))
        shown = self.originals.all
        items.append(menus.item(f"{'✓ ' if shown else ''}Les originaux des versions et les RAW",
                                lambda: self.originals.set_all(not shown)))
        copies = self.originals.all_copies
        items.append(menus.item(f"{'✓ ' if copies else ''}Toutes les copies d'une même photo",
                                lambda: self.originals.set_all_copies(not copies)))
        return items

    @Property(bool, notify=changed)
    def summary(self) -> bool:
        """The episodes showing (the mosaic button lit)."""
        return self.grid.summarised

    @Property(str, notify=changed)
    def summaryRefused(self) -> str:
        """Why the episodes cannot show in this view ("" if they can): greyed, said."""
        return "" if self.grid.by_episodes else "La corbeille se montre photo par photo, pour restaurer ou détruire"

    @Slot()
    def toggleSummary(self) -> None:
        self.set_summary(not self.grid.summarised)

    def set_summary(self, on: bool) -> None:
        """The episodes or all the photos (grouped as chosen)."""
        self.settings.setValue("display/summary", on)
        self.regrouping.emit()
        if self.grid.set_grouping(self.grid.grouping, summary=on):
            self.rowsChanged.emit()
        self.changed.emit()

    def prepare(self, grouping, summary: bool) -> None:
        """Grouped otherwise by another hand (an episode opened, and back),
        laid out by the refresh to come; not kept in the settings."""
        self.grid.set_grouping(grouping, summary, lay=False)

    def follow(self, grouping, summary: bool) -> None:
        """Grouped otherwise by another hand, now; not kept in the settings."""
        self.grid.set_grouping(grouping, summary)
        self.changed.emit()

    def set_grouping(self, grouping) -> None:
        """All the photos, grouped so (from the episodes too)."""
        self.settings.setValue("display/grouping", grouping.key)
        self.settings.setValue("display/summary", False)
        self.regrouping.emit()
        if self.grid.set_grouping(grouping, summary=False):
            self.rowsChanged.emit()
        self.changed.emit()

    @Property(int, notify=fontSizeChanged)
    def fontSize(self) -> int:
        return int(self.settings.value("font_size", DEFAULT_FONT_SIZE))

    @Slot(int)
    def changeFontSize(self, step: int) -> None:
        current = self.fontSize
        i = min(range(len(FONT_SIZES)), key=lambda k: abs(FONT_SIZES[k] - current))
        self.setFontSize(FONT_SIZES[max(0, min(len(FONT_SIZES) - 1, i + step))])

    def setFontSize(self, size: int) -> None:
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
        header = HEADER_HEIGHT + 2 * (self.fontSize - DEFAULT_FONT_SIZE) + self.page.theme.now.title_room
        if self.grid.set_sizes(height, header):
            self.rowsChanged.emit()
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def kinds(self):
        """The kinds of display there are (presentation/displays.DISPLAYS): the choice
        shows only when there is more than one; one that cannot show now is
        greyed, with its reason."""
        displays = self.page.displays
        kinds = []
        for d in (d for d in displays.all if d.offered):
            reason = displays.refused(d)
            kinds.append({"key": d.key, "label": d.label, "enabled": not reason, "tip": reason})
        return kinds

    @Property(str, notify=changed)
    def kind(self) -> str:
        return self.page.display_kind

    @Slot(str)
    def setKind(self, key: str) -> None:
        self.page.show_as(key)
