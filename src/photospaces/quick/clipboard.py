"""« Copier », then « Coller » in another program: a message, a folder, a text (docs/08).

The simplest way out: nothing is asked. What is pasted has passed a frontier: the photos as
shown, never the files themselves; called as they are, or not (« Copier sans les noms »).
Each program takes, of what is offered, the kind it knows: files (a folder), a little page
with the pictures in it (a message: Thunderbird pastes no file), a picture when there is
one (a drawing, a text).

The files are in the cache, in a folder of their own for each copy: a message being
written reads them only when it is sent, so they stay a few days.
"""

from __future__ import annotations

import base64
import html
import shutil
import time
import uuid
from collections.abc import Iterable
from functools import partial
from pathlib import Path

from PySide6.QtCore import QMimeData, QObject, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QImage

from photospaces.core.elements import is_decodable
from photospaces.core.frontier import Frontier
from photospaces.core.production import FILE_NAME, FlatPicture, Piece, file_names
from photospaces.quick.batch import Batch
from photospaces.quick.lending import Lending
from photospaces.quick.text import number, plural

SIDE = 1600  # Fine on a screen, light in a message (~0,3 Mo, measured on 40 photos; 0,35 s each to make).
KEPT_DAYS = 7
IN_A_PAGE = 20  # No more photos than that in the little page: it is held in memory.
SHOWN_AT = 640  # Their longest side there, on the screen; the picture itself is whole.


class Clipboard(QObject):
    def __init__(self, page, folder: Path | None = None) -> None:
        super().__init__(page)
        self.page = page
        self._folder = folder
        self.batch = Batch(self)
        self.lending = Lending()

    @property
    def folder(self) -> Path:
        if self._folder is None:
            from photospaces.core.thumbnails import default_cache_dir
            self._folder = default_cache_dir() / "presse-papiers"
        return self._folder

    def copy(self, paths: Iterable[Path], frontier: Frontier) -> None:
        library = self.page.library
        elements = library.elements_of(library.ids_of(paths))
        away = [e for e in elements if library.is_unplugged(e)]
        others = [e for e in elements if e not in away and not is_decodable(e.path)]
        photos = [e for e in elements if e not in away and e not in others]
        left = []
        if others:
            left.append(f"{plural(len(others), 'vidéo ou document', 'vidéos ou documents')}")
        if away:
            left.append(f"{plural(len(away), 'photo')} sur un disque débranché")
        if not photos:
            if left:
                self.page.notice.say(f"Rien n'a été copié : {' et '.join(left)}.")
            return
        production = FlatPicture(SIDE)
        named = frontier.out.passes(FILE_NAME)
        self.batch.start(
            {p: partial(frontier.pass_out, production, p) for p in (Piece(e.path, library.edits.of(e)) for e in photos)},
            self._say, lambda made: self._put(made, production.extension, named, left))

    def stop(self) -> None:
        """« Arrêter »: what was in the clipboard is still there."""
        if self.batch.running:
            self.batch.stop()
            self.page.progress.set("", 0, 0)

    def _say(self, done: int, total: int) -> None:
        self.page.progress.set(f"Copie : {number(done)} photos prêtes sur {number(total)}", done, total)

    def _put(self, made: dict[Piece, bytes | Exception], extension: str, named: bool, left: list[str]) -> None:
        self.page.progress.set("", 0, 0)
        pictures = {p: m for p, m in made.items() if not isinstance(m, Exception)}
        if unread := len(made) - len(pictures):
            left = [*left, f"{plural(unread, 'photo')} illisible{'s' if unread > 1 else ''}"]
        aside = f"Laissé de côté : {' et '.join(left)}." if left else ""
        if not pictures:
            self.page.notice.say(f"Rien n'a été copié. {aside}")
            return
        try:
            files = self._write(pictures, file_names(list(pictures), extension, named))
        except OSError as error:  # The disk full.
            self.page.questions.tell("Copier", "Les photos n'ont pas pu être copiées.", str(error))
            return
        QGuiApplication.clipboard().setMimeData(
            _given(files, list(pictures.values()), self.lending.lend(files)))
        said = "1 photo copiée" if len(files) == 1 else f"{number(len(files))} photos copiées"
        self.page.notice.say(f"{said} : choisissez « Coller » là où vous la voulez. {aside}".strip()
                             if len(files) == 1 else
                             f"{said} : choisissez « Coller » là où vous les voulez. {aside}".strip())

    def _write(self, pictures: dict[Piece, bytes], names: list[str]) -> list[Path]:
        self._tidy()
        folder = self.folder / uuid.uuid4().hex[:12]
        folder.mkdir(parents=True)
        files = [folder / name for name in names]
        for file, picture in zip(files, pictures.values()):
            file.write_bytes(picture)
        return files

    def _tidy(self) -> None:
        """The copies of some days ago go."""
        if not self.folder.is_dir():
            return
        for old in self.folder.iterdir():
            if old.is_dir() and time.time() - old.stat().st_mtime > KEPT_DAYS * 86400:
                shutil.rmtree(old, ignore_errors=True)


def _given(files: list[Path], pictures: list[bytes], lent: dict[str, bytes]) -> QMimeData:
    urls = [QUrl.fromLocalFile(str(f)) for f in files]
    data = QMimeData()
    data.setUrls(urls)
    # The file managers that do not read the list alone (Caja, Nemo).
    data.setData("x-special/gnome-copied-files",
                 "\n".join(["copy", *(bytes(u.toEncoded()).decode() for u in urls)]).encode())
    for format, key in lent.items():
        data.setData(format, key)
    if len(pictures) <= IN_A_PAGE:
        data.setHtml("\n".join(map(_in_page, files, pictures)))
    if len(pictures) == 1:
        data.setImageData(QImage.fromData(pictures[0]))
    return data


def _in_page(file: Path, picture: bytes) -> str:
    """The picture itself, not where it is: nothing more to read."""
    size = QImage.fromData(picture).size()
    if max(size.width(), size.height()) > SHOWN_AT:
        size = size.scaled(SHOWN_AT, SHOWN_AT, Qt.AspectRatioMode.KeepAspectRatio)
    return (f'<p><img src="data:image/jpeg;base64,{base64.b64encode(picture).decode()}" '
            f'alt="{html.escape(file.stem)}" width="{size.width()}" height="{size.height()}"></p>')


__all__ = ["Clipboard"]
