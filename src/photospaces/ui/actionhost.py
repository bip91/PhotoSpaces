"""The program's verbs for core.actions (``Host``), as the Widgets window does them."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox

from photospaces.core.library import STARS


class WindowHost:
    def __init__(self, window) -> None:
        self.window = window
        self.controller = window.controller

    def set_stars(self, paths: Sequence[Path], stars: int) -> None:
        self.controller.set_stars(list(paths), stars)

    def more_stars(self, paths: Sequence[Path]) -> None:
        """One more star than the first photo has; after three, none."""
        if paths:
            library = self.controller.library
            self.controller.set_stars(list(paths), (library.stars(paths[0]) + 1) % (STARS + 1))

    def add_to_album(self, album_id: str, paths: Sequence[Path]) -> None:
        self.controller.add_to_album(album_id, list(paths))

    def create_album(self, name: str, paths: Sequence[Path]) -> tuple[str, str]:
        album = self.controller.create_album(name, list(paths))
        return album.id, album.name

    def remove_from_album(self, album_id: str, paths: Sequence[Path]) -> None:
        self.controller.remove_from_album(album_id, list(paths))

    def check_all(self) -> None:
        self.controller.check_all(e.path for e in self.window.model.elements())

    def invert(self) -> None:
        self.controller.invert(e.path for e in self.window.model.elements())

    def clear_checks(self) -> None:
        self.controller.clear_selection()

    def trash(self, paths: Sequence[Path]) -> None:
        self.window.trash(list(paths))

    def restore(self, paths: Sequence[Path] | None) -> None:
        self.window.restore(None if paths is None else list(paths))

    def empty_trash(self) -> None:
        self.controller.empty_trash()

    def show_large(self, paths: Sequence[Path], one: bool) -> None:
        if one:
            self.window.open_large(paths[0])
        else:
            self.window.open_checked_large()

    def output(self, output: str, paths: Sequence[Path]) -> None:
        """Only in the QML page, like the book."""
        QMessageBox.information(self.window, "Sortie",
                                "Ceci est dans la nouvelle présentation de la photothèque "
                                "(commande « photospaces »).")

    def present(self, presentation: str, paths: Sequence[Path]) -> None:
        """Only in the QML page (« photospaces »): the Widgets one has neither
        the slideshow nor the book."""
        from photospaces.core.viewers import VIEWERS
        QMessageBox.information(self.window, VIEWERS[presentation].label,
                                "Ceci est dans la nouvelle présentation de la photothèque "
                                "(commande « photospaces »).")

    def open_externally(self, path: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def show_folder(self, path: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))

    def check_days(self, paths: Sequence[Path]) -> None:
        days = {e.day for e in map(self.window.library.get, paths) if e is not None}
        self.controller.check_all(e.path for e in self.window.model.elements() if e.day in days)

    def show_info(self, path: Path) -> None:
        self.window._info(path)

    def show_checked(self) -> None:
        self.window.panel.select("checked")

    def save_search(self) -> None:
        self.window.save_search()

    def choose_folder(self) -> None:
        self.window.ask_folder()

    def change_font_size(self, step: int) -> None:
        self.window.change_font_size(step)

    def undo(self) -> None:
        self.controller.undo_stack.undo()
