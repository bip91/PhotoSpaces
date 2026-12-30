"""The page's displays (decided 2026-12-20, docs/maquette/VueEnGrand.html):
« Grille | En grand | Carte », the same view, the column and the
search kept, one display at a time; « Retouche », opened by the verb
« Retoucher », is one too.

Each display is an object: whether it is the one showing, why it cannot show
now, how it opens from the one showing, how it follows another view or
search. ``PageDisplays`` composes them for the page; a new display is one
more class, without a branch in the page.
"""

from __future__ import annotations

from photospaces.presentation.displays import DISPLAYS


class PageDisplay:
    """One display of the page (its zones: ``page.viewer``, ``page.map``,
    ``page.retouch``)."""

    key = ""
    offered = True  # In the switch at the top.
    no_current = ""  # Why it has no current photo (the map), if so: retouching needs one.

    def __init__(self, page) -> None:
        self.page = page

    @property
    def label(self) -> str:
        return DISPLAYS[self.key].label

    def showing(self) -> bool:
        """Whether it is the one showing."""
        raise NotImplementedError

    def refused(self, shown: PageDisplay) -> str:
        """Why it cannot show now, from ``shown``; "" if it can."""
        return ""

    def enter(self, shown: PageDisplay) -> None:
        """Show it in place of ``shown`` (which has left)."""
        raise NotImplementedError

    def leave(self) -> None:
        """Another display shows: what it puts away of its own."""

    def follow(self) -> None:
        """Another view or search: it shows it in its turn."""


class GridDisplay(PageDisplay):
    key = "grid"

    def showing(self) -> bool:
        page = self.page
        return not page.viewer.shown and not page.map.shown

    def enter(self, shown):
        self.page.viewer.close()
        self.page.map.close()


class LargeDisplay(PageDisplay):
    """« En grand »: from the current photo, the last template chosen."""

    key = "large"

    def showing(self) -> bool:
        return self.page.viewer.shown and not self.page.retouch.on

    def refused(self, shown):
        page = self.page
        if page.trash_mode:  # A double click opens its file in the system's viewer.
            return "Dans la corbeille, une photo s'ouvre par un double clic"
        if not page.grid.members:
            return "Aucune photo à voir ici"
        return ""

    def enter(self, shown):
        page = self.page
        if page.viewer.shown:  # From « Retouche »: its tools gone, the big view is there.
            return
        current = page.grid.element(page.grid.current)
        if current is not None and not page.trash_mode:
            page.open_viewer(current.path, "")

    def follow(self):
        page = self.page
        if page.trash_mode or not page.grid.members:
            page.viewer.close()
        else:
            current = page.grid.element(page.grid.current)
            page.open_viewer(current.path if current is not None else None, page.viewer.template)


class RetouchDisplay(LargeDisplay):
    """« Retouche »: the big view on the current photo alone, its tools on the
    right; « En grand » from it closes the tools only."""

    key = "retouch"
    offered = False  # Something one does, not a way to show: the verb « Retoucher » (2026-12-29).

    def showing(self) -> bool:
        return self.page.viewer.shown and self.page.retouch.on

    def refused(self, shown):
        page = self.page
        if shown.no_current:
            return shown.no_current
        if page.trash_mode or not page.grid.members:
            return "Aucune photo à retoucher ici"
        return ""

    def enter(self, shown):
        self.page.retouch.open()

    def leave(self):
        self.page.retouch.close()  # The big view as it was before.


class MapDisplay(PageDisplay):
    """« Carte »: the view's photos by their places (warned first)."""

    key = "map"
    no_current = "La carte n'a pas de photo courante : passez par « Grille » ou « En grand »"

    def showing(self) -> bool:
        return self.page.map.shown

    def enter(self, shown):
        paths = self.page.view_photos()
        if paths:
            self.page.map.open(paths, self.page.view.label)

    def follow(self):
        page = self.page
        paths = page.view_photos()
        if paths:
            page.map.show(paths, page.view.label)
        else:
            page.map.close()


class PageDisplays:
    """The page's displays, in the order of the switch."""

    def __init__(self, page) -> None:
        self.page = page
        self.grid, self.large, self.map, self.retouch = (
            GridDisplay(page), LargeDisplay(page), MapDisplay(page), RetouchDisplay(page))
        self.all = (self.grid, self.large, self.map, self.retouch)

    def of(self, key: str) -> PageDisplay | None:
        return next((d for d in self.all if d.key == key), None)

    @property
    def shown(self) -> PageDisplay:
        """The one showing (retouching is showing large too: asked first)."""
        return next(d for d in (self.retouch, self.large, self.map, self.grid) if d.showing())

    def refused(self, display: PageDisplay) -> str:
        """Why it cannot show now (the grid's mode first: the episodes are a grid's)."""
        mode = self.page.grid.mode
        if display.key not in mode.displays:
            return mode.elsewhere
        return display.refused(self.shown)

    def show(self, display: PageDisplay) -> None:
        shown = self.shown
        if display is shown or self.refused(display):
            return
        shown.leave()
        display.enter(shown)

    def follow(self) -> None:
        self.shown.follow()
