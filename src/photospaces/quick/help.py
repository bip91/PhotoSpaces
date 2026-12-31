"""« Aide » (F1): the manual, read in the application (presentation/manual), and « À propos »."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from photospaces.core.collections import default_data_dir
from photospaces.core.thumbnails import default_cache_dir
from photospaces.presentation.about import ABOUT, about
from photospaces.presentation.manual import Block, Manual, Section
from photospaces.quick.column import column_line
from photospaces.quick.sidepage import SidePage


TUTORIAL = "tutorial"


class HelpView(SidePage):
    moved = Signal()  # Another page: from its top.

    def __init__(self, page) -> None:
        super().__init__(page)
        kept = page.library.engine.universe_path
        self.manual = Manual(more=[about((
            ("Vos noms, albums, étiquettes, retouches",
             default_data_dir() if str(kept) == ":memory:" else Path(kept).parent),
            ("Les vignettes, refaites au besoin", default_cache_dir())))])
        self.opener = QDesktopServices.openUrl  # Tests: their own.
        self._key = self.manual.chapters[0].key

    @Slot()
    def openHere(self) -> None:
        """F1: at what one is doing."""
        page = self.page
        self.open("9-regler.md" if page.preferences.shown else "5-retoucher.md" if page.display_kind == "retouch"
                  else "4-qui-ou-quoi.md" if page.tab == "tags" else "")

    def go(self, key: str) -> None:
        if key == TUTORIAL:
            self.page.tutorial.start()
            return
        if self.manual.get(key) is not None:
            self._key = key
            self.moved.emit()

    def column(self) -> list[dict]:
        return [column_line("entry", "Premiers gestes, pas à pas", key=TUTORIAL, icon="eye",
                            tooltip="Cocher, ranger, chercher, annuler : sur vos propres photos"),
                column_line("section", "Le manuel"), *(column_line("entry", c.title, key=c.key) for c in self.manual.pages),
                column_line("section", "Le logiciel"), *(column_line("entry", c.title, key=c.key) for c in self.manual.more)]

    def current(self) -> str:
        return self._key

    def heading(self) -> str:
        if not self._text:
            return self.manual.get(self._key).title
        return f"« {self._text.strip()} » dans l'aide" if self._content else "L'aide n'en parle pas"

    def middle(self) -> list[dict]:
        found = self.manual.search(self._text) if self._text else self.manual.get(self._key).sections
        return [self._section(s) for s in found]

    def _section(self, section: Section) -> dict:
        title = section.title
        if self._text:
            title = " · ".join(filter(None, (section.chapter, title)))
        return {"title": title, "blocks": [self._block(b) for b in section.blocks
                                            if not (self._text and b.kind == "image")]}  # Found: its words.

    @staticmethod
    def _block(block: Block) -> dict:
        return {"kind": block.kind, "text": block.text, "rows": [list(r) for r in block.rows],
                "image": QUrl.fromLocalFile(str(block.image)).toString() if block.image else ""}

    @Slot(str)
    def follow(self, link: str) -> None:
        """To another chapter, or out, in the browser."""
        if self.manual.get(link) is not None:
            self.choose(link)
        elif link.startswith("https://"):
            self.opener(QUrl(link))


__all__ = ["ABOUT", "HelpView"]
