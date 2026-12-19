"""The program's verbs for core.actions (``Host``), as the Widgets window does them."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path


class WindowHost:
    def __init__(self, window) -> None:
        self.window = window
        self.controller = window.controller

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
        self.controller.check_all(e.path for e in self.window.model.elements())

    def invert(self) -> None:
        self.controller.invert(e.path for e in self.window.model.elements())

    def clear_checks(self) -> None:
        self.controller.clear_selection()

    def trash(self, paths: Sequence[Path]) -> None:
        self.window.trash(list(paths))

    def restore_all(self) -> None:
        self.window.restore(None)

    def empty_trash(self) -> None:
        self.controller.empty_trash()

    def show_large(self, paths: Sequence[Path]) -> None:
        self.window.open_checked_large()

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
