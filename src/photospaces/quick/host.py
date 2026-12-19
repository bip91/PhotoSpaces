"""The program's verbs for core.actions (``Host``), as the QML page does them."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


class PageHost:
    def __init__(self, page) -> None:
        self.page = page
        self.controller = page.controller

    def set_favorite(self, paths: Sequence[Path], on: bool) -> None:
        self.controller.set_favorite(list(paths), on)

    def add_to_album(self, album_id: str, paths: Sequence[Path]) -> None:
        self.controller.add_to_album(album_id, list(paths))

    def create_album(self, name: str, paths: Sequence[Path]) -> tuple[str, str]:
        album = self.controller.create_album(name, list(paths))
        return album.id, album.name

    def remove_from_album(self, album_id: str, paths: Sequence[Path]) -> None:
        self.controller.remove_from_album(album_id, list(paths))

    def check_all(self) -> None:
        self.controller.check_all(e.path for e in self.page.grid.elements)

    def invert(self) -> None:
        self.controller.invert(e.path for e in self.page.grid.elements)

    def clear_checks(self) -> None:
        self.controller.clear_selection()

    def trash(self, paths: Sequence[Path]) -> None:
        self.page.trash(list(paths))

    def restore(self, paths: Sequence[Path] | None) -> None:
        self.page.restore(None if paths is None else list(paths))

    def empty_trash(self) -> None:
        self.controller.empty_trash()

    def show_large(self, paths: Sequence[Path], one: bool) -> None:
        if one:
            self.page.open_large(paths[0])
        elif paths:
            self.page._show_big(list(paths), None, "Photos cochées")

    def open_externally(self, path: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def show_folder(self, path: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))

    def check_days(self, paths: Sequence[Path]) -> None:
        days = {e.day for e in map(self.page.library.get, paths) if e is not None}
        self.controller.check_all(e.path for e in self.page.grid.elements if e.day in days)

    def show_info(self, path: Path) -> None:
        self.page.show_info(path)

    def show_checked(self) -> None:
        self.page.showChecked()

    def save_search(self) -> None:
        self.page.saveSearch()

    def choose_folder(self) -> None:
        self.page.askFolder()

    def change_font_size(self, step: int) -> None:
        self.page.changeFontSize(step)

    def undo(self) -> None:
        self.controller.undo_stack.undo()
