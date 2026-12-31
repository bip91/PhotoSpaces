"""Photos on their way out, to whatever ``Destination`` (docs/08): made as shown, in worker
threads, through a frontier, put in a folder of their own, then handed over.

What stays aside is said (a video, a disk unplugged). The files are in the cache: a message
being written reads them only when it is sent, so they stay a few days.
"""

from __future__ import annotations

import shutil
import time
import uuid
from collections.abc import Iterable
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject

from photospaces.core.elements import is_decodable
from photospaces.core.frontier import Frontier
from photospaces.core.production import FILE_NAME, FlatPicture, Piece, file_names
from photospaces.quick.batch import Batch
from photospaces.quick.destinations import ClipboardDestination, Destination, MailDestination, Undelivered
from photospaces.quick.lending import Lending
from photospaces.quick.text import number, plural

KEPT_DAYS = 7


class Sending(QObject):
    def __init__(self, page, folder: Path | None = None) -> None:
        super().__init__(page)
        self.page = page
        self._folder = folder
        self.batch = Batch(self)
        self._to: Destination | None = None
        lending = Lending()
        self.destinations = {d.key: d for d in (ClipboardDestination(lending), MailDestination(lending))}

    @property
    def folder(self) -> Path:
        if self._folder is None:
            from photospaces.core.thumbnails import default_cache_dir
            self._folder = default_cache_dir() / "presse-papiers"
        return self._folder

    def send(self, key: str, paths: Iterable[Path], frontier: Frontier) -> None:
        to = self.destinations[key]
        if self.batch.running and self._to is not to:  # The same again: it takes the place of the first.
            self.page.notice.say("Des photos sont déjà en préparation : attendez un instant.")
            return
        if why := to.refusal():
            self.page.questions.tell(to.name, why)
            return
        library = self.page.library
        elements = library.elements_of(library.ids_of(paths))
        away = [e for e in elements if library.is_unplugged(e)]
        others = [e for e in elements if e not in away and not is_decodable(e.path)]
        photos = [e for e in elements if e not in away and e not in others]
        left = []
        if others:
            left.append(plural(len(others), "vidéo ou document", "vidéos ou documents"))
        if away:
            left.append(f"{plural(len(away), 'photo')} sur un disque débranché")
        if not photos:
            if left:
                self.page.notice.say(f"{to.nothing} : {' et '.join(left)}.")
            return
        self._to = to
        production = FlatPicture(to.side)
        pieces = [Piece(e.path, library.edits.of(e)) for e in photos]
        self.batch.start({p: partial(frontier.pass_out, production, p) for p in pieces}, self._say,
                         partial(self._made, to, production.extension, frontier.out.passes(FILE_NAME), left))

    def stop(self) -> None:
        """« Arrêter »: nothing was handed over."""
        if self.batch.running:
            self.batch.stop()
            self.page.progress.set("", 0, 0)

    def _say(self, done: int, total: int) -> None:
        self.page.progress.set(f"{self._to.name} : {number(done)} photos prêtes sur {number(total)}", done, total)

    def _made(self, to: Destination, extension: str, named: bool, left: list[str],
              made: dict[Piece, bytes | Exception]) -> None:
        self.page.progress.set("", 0, 0)
        pictures = {p: m for p, m in made.items() if not isinstance(m, Exception)}
        if unread := len(made) - len(pictures):
            left = [*left, f"{plural(unread, 'photo')} illisible{'s' if unread > 1 else ''}"]
        aside = f" Laissé de côté : {' et '.join(left)}." if left else ""
        if not pictures:
            self.page.notice.say(f"{to.nothing}.{aside}")
            return

        def hand_over() -> None:
            try:
                files = self._write(pictures, file_names(list(pictures), extension, named))
                self.page.notice.say(to.deposit(files, list(pictures.values())) + aside)
            except (OSError, Undelivered) as error:  # The disk full, a program that does not answer.
                self.page.questions.tell(to.name, f"{to.nothing}.", str(error))
        if doubt := to.doubt(sum(map(len, pictures.values())), len(pictures)):
            self.page.questions.confirm(to.name, doubt, "", "Continuer quand même", "Ne rien faire", hand_over)
        else:
            hand_over()

    def _write(self, pictures: dict[Piece, bytes], names: list[str]) -> list[Path]:
        self._tidy()
        folder = self.folder / uuid.uuid4().hex[:12]
        folder.mkdir(parents=True)
        files = [folder / name for name in names]
        for file, picture in zip(files, pictures.values()):
            file.write_bytes(picture)
        return files

    def _tidy(self) -> None:
        """Those of some days ago go."""
        if not self.folder.is_dir():
            return
        for old in self.folder.iterdir():
            if old.is_dir() and time.time() - old.stat().st_mtime > KEPT_DAYS * 86400:
                shutil.rmtree(old, ignore_errors=True)


__all__ = ["Sending"]
