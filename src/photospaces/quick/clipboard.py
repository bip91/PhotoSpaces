"""« Copier », then « Coller » in another program: a message, a folder, a text (docs/08).

The simplest way out: nothing is asked. What is pasted has passed the frontier « Photo
seule »: the photos as shown, never the files themselves, nor their names. They are given as
files (attached, put in a folder) and, when there is one, as a picture too (put in a text).

The files are in the cache, in a folder of their own for each copy: a message being
written reads them only when it is sent, so they stay a few days.
"""

from __future__ import annotations

import shutil
import time
import uuid
from collections.abc import Iterable
from functools import partial
from pathlib import Path

from PySide6.QtCore import QMimeData, QObject, QUrl
from PySide6.QtGui import QGuiApplication, QImage

from photospaces.core.elements import is_decodable
from photospaces.core.frontier import PHOTO_ONLY
from photospaces.core.production import FlatPicture, Piece
from photospaces.quick.batch import Batch
from photospaces.quick.text import number, plural

SIDE = 1600  # Fine on a screen, light in a message (~0,3 Mo, measured on 40 photos; 0,35 s each to make).
KEPT_DAYS = 7


class Clipboard(QObject):
    def __init__(self, page, folder: Path | None = None) -> None:
        super().__init__(page)
        self.page = page
        self._folder = folder
        self.batch = Batch(self)

    @property
    def folder(self) -> Path:
        if self._folder is None:
            from photospaces.core.thumbnails import default_cache_dir
            self._folder = default_cache_dir() / "presse-papiers"
        return self._folder

    def copy(self, paths: Iterable[Path]) -> None:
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
        self.batch.start(
            {e.id: partial(PHOTO_ONLY.pass_out, production, Piece(e.path, library.edits.of(e))) for e in photos},
            self._say, lambda made: self._put(made, production.extension, left))

    def stop(self) -> None:
        """« Arrêter »: what was in the clipboard is still there."""
        if self.batch.running:
            self.batch.stop()
            self.page.progress.set("", 0, 0)

    def _say(self, done: int, total: int) -> None:
        self.page.progress.set(f"Copie : {number(done)} photos prêtes sur {number(total)}", done, total)

    def _put(self, made: dict[str, bytes | Exception], extension: str, left: list[str]) -> None:
        self.page.progress.set("", 0, 0)
        pictures = [m for m in made.values() if not isinstance(m, Exception)]
        if unread := len(made) - len(pictures):
            left = [*left, f"{plural(unread, 'photo')} illisible{'s' if unread > 1 else ''}"]
        aside = f"Laissé de côté : {' et '.join(left)}." if left else ""
        if not pictures:
            self.page.notice.say(f"Rien n'a été copié. {aside}")
            return
        try:
            files = self._write(pictures, extension)
        except OSError as error:  # The disk full.
            self.page.questions.tell("Copier", "Les photos n'ont pas pu être copiées.", str(error))
            return
        QGuiApplication.clipboard().setMimeData(_given(files, pictures))
        said = "1 photo copiée" if len(files) == 1 else f"{number(len(files))} photos copiées"
        self.page.notice.say(f"{said} : choisissez « Coller » là où vous la voulez. {aside}".strip()
                             if len(files) == 1 else
                             f"{said} : choisissez « Coller » là où vous les voulez. {aside}".strip())

    def _write(self, pictures: list[bytes], extension: str) -> list[Path]:
        """Each under a neutral name: neither the file's, nor the view's (it may name someone)."""
        self._tidy()
        folder = self.folder / uuid.uuid4().hex[:12]
        folder.mkdir(parents=True)
        width = max(2, len(str(len(pictures))))
        files = [folder / (f"Photo{extension}" if len(pictures) == 1 else f"Photo {k:0{width}}{extension}")
                 for k in range(1, len(pictures) + 1)]
        for file, picture in zip(files, pictures):
            file.write_bytes(picture)
        return files

    def _tidy(self) -> None:
        """The copies of some days ago go."""
        if not self.folder.is_dir():
            return
        for old in self.folder.iterdir():
            if old.is_dir() and time.time() - old.stat().st_mtime > KEPT_DAYS * 86400:
                shutil.rmtree(old, ignore_errors=True)


def _given(files: list[Path], pictures: list[bytes]) -> QMimeData:
    urls = [QUrl.fromLocalFile(str(f)) for f in files]
    data = QMimeData()
    data.setUrls(urls)
    # The file managers that do not read the list alone (Caja, Nemo).
    data.setData("x-special/gnome-copied-files",
                 "\n".join(["copy", *(bytes(u.toEncoded()).decode() for u in urls)]).encode())
    if len(pictures) == 1:
        data.setImageData(QImage.fromData(pictures[0]))
    return data


__all__ = ["Clipboard"]
