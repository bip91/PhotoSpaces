"""Photos on their way out, to whatever ``Destination`` (docs/08): made as shown, in worker
threads, through a frontier, each put in the destination's package as soon as it is made
(never all held in memory), which is then handed over. What stays aside is said.
"""

from __future__ import annotations

import errno
import json
import shutil
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject, QThreadPool, QUrl

from photospaces.core.elements import Element, Kind, is_decodable
from photospaces.core.frontier import Frontier
from photospaces.core.nextcloud import CloudError
from photospaces.core.paths import within
from photospaces.core.packaging import Package
from photospaces.core.production import FILE_NAME, FlatPicture, Piece, Production, Unreadable
from photospaces.quick.batch import Batch
from photospaces.quick.destinations import ClipboardDestination, Destination, MailDestination, Undelivered
from photospaces.quick.lending import Lending
from photospaces.quick.text import number, plural

KEPT_DAYS = 7
FOLDERS_KEPT = 20


@dataclass
class Lot:
    """The photos asked for: those that can go, in order, the others with why."""

    photos: list[Element] = field(default_factory=list)
    left: list[tuple[Element, str]] = field(default_factory=list)

    @property
    def aside(self) -> str:
        """« Laissé de côté : 2 vidéos, 1 document. »; "" if nothing is."""
        reasons: dict[str, int] = {}
        for _, why in self.left:
            reasons[why] = reasons.get(why, 0) + 1
        said = {"video": ("vidéo", "vidéos"), "other": ("document", "documents"),
                "away": ("photo d'un disque débranché", "photos d'un disque débranché"),
                "unread": ("photo illisible", "photos illisibles")}
        return f"Laissé de côté : {', '.join(plural(n, *said[why]) for why, n in reasons.items())}." if reasons else ""


class Sending(QObject):
    def __init__(self, page, folder: Path | None = None) -> None:
        super().__init__(page)
        self.page = page
        self._folder = folder
        self.batch = Batch(self)
        self._aside = QThreadPool(self)
        self._to: Destination | None = None
        self._package: Package | None = None
        self.destinations = {d.key: d for d in (ClipboardDestination(Lending()), MailDestination(page))}
        # The folders the person copied to, the last first.
        try:
            self.folders = tuple(map(str, json.loads(page.settings.value("send/folders", "[]") or "[]")))
        except ValueError:
            self.folders = ()

    @property
    def folder(self) -> Path:
        """Where what is not to stay waits: the cache. A message being written reads its photos
        only when it is sent: a few days."""
        if self._folder is None:
            from photospaces.core.thumbnails import default_cache_dir
            self._folder = default_cache_dir() / "presse-papiers"
        return self._folder

    def used(self, folder: Path) -> None:
        self.folders = (str(folder), *(f for f in self.folders if f != str(folder)))[:FOLDERS_KEPT]
        self.page.settings.setValue("send/folders", json.dumps(self.folders))

    def forget_folders(self) -> None:
        self.folders = ()
        self.page.settings.setValue("send/folders", "[]")

    def accepted(self, url: QUrl, title: str) -> Path | None:
        """The folder chosen to write in; None, and said, if it cannot be."""
        folder = Path(url.toLocalFile())
        inside = next((r for r in self.page.library.roots if within(r)(folder)), None)
        if url.isLocalFile() and inside is None:
            return folder
        self.page.questions.tell(  # Nothing is written among her photos (CLAUDE.md).
            title, "Choisissez un autre dossier.",
            f"Celui-ci est dans « {inside.name} », parmi vos photos : la photothèque n'y écrit rien."
            if inside is not None else "Celui-ci n'est pas sur cet ordinateur.")
        return None

    def lot(self, paths: Iterable[Path]) -> Lot:
        library, lot = self.page.library, Lot()
        for e in library.elements_of(library.ids_of(paths)):
            why = "away" if library.is_unplugged(e) else "" if is_decodable(e.path) else \
                "video" if e.kind is Kind.VIDEO else "other"
            if why:
                lot.left.append((e, why))
            else:
                lot.photos.append(e)
        return lot

    def send(self, key: str, paths: Iterable[Path], frontier: Frontier) -> None:
        to, lot = self.destinations[key], self.lot(paths)
        if self.busy(to):
            return
        if lot.photos:
            to.prepare(len(lot.photos), partial(self.start, to, lot, frontier))
        elif lot.left:
            self.page.notice.say(f"{to.nothing}. {lot.aside}")

    def busy(self, to: Destination | None = None) -> bool:
        """Something else is on its way: said. (The same again takes the place of the first.)"""
        if not self.batch.running or self._to is to:
            return False
        self.page.notice.say("Des photos sont déjà en préparation : attendez un instant.")
        return True

    def start(self, to: Destination, lot: Lot, frontier: Frontier) -> None:
        """Their files here first (a server's photos)."""
        self.page.fetching.then([e.path for e in lot.photos], partial(self._start, to, lot, frontier))

    def _start(self, to: Destination, lot: Lot, frontier: Frontier) -> None:
        library = self.page.library
        self.stop()
        self._tidy()
        production = FlatPicture(to.side)
        pieces = [Piece(e.path, library.edits.of(e)) for e in lot.photos]
        try:
            package = to.package(self.folder)
        except OSError as error:
            self._failed(to, error)
            return
        self._to, self._package = to, package
        names = package.order = to.names(pieces, production.extension, frontier.out.passes(FILE_NAME))
        self.batch.start({p: partial(_one, frontier, production, p, name, package) for p, name in zip(pieces, names)},
                         self._say, partial(self._made, to, lot, package))

    def stop(self) -> None:
        """« Arrêter »: nothing was handed over, nothing is left."""
        if self.batch.running:
            self.batch.stop()
            self._discard(self._package)
            self.page.progress.set("", 0, 0)

    def _discard(self, package: Package) -> None:
        """In a thread: a server is asked, or one photo is still being written."""
        def go() -> None:
            try:
                package.discard()
            except (CloudError, OSError):
                pass  # Out of reach: it stays under its temporary name, without a link.
        self._aside.start(go)

    def close(self) -> None:
        self.stop()
        self.batch.close()
        self._aside.waitForDone()

    def _say(self, done: int, total: int) -> None:
        self.page.progress.set(f"{self._to.name} : {number(done)} photos prêtes sur {number(total)}", done, total)

    def _made(self, to: Destination, lot: Lot, package: Package, made: dict[Piece, Exception | None]) -> None:
        self.page.progress.set("", 0, 0)
        wrong = next((e for e in made.values() if isinstance(e, Exception) and not isinstance(e, Unreadable)), None)
        if wrong is not None:  # The disk full or taken away: not half of it.
            self._discard(package)
            self._failed(to, wrong)
            return
        lot = Lot(lot.photos, lot.left + [(e, "unread") for e, m in zip(lot.photos, made.values()) if m is not None])
        count = sum(m is None for m in made.values())
        if not count:
            self._discard(package)
            self.page.notice.say(f"{to.nothing}. {lot.aside}")
            return

        def hand_over() -> None:
            try:
                self.page.notice.say(f"{to.deposit(package)} {lot.aside}".strip())
            except (OSError, Undelivered) as error:  # A program that does not answer.
                self._failed(to, error)

        def closed(found: dict) -> None:
            self.page.progress.set("", 0, 0)
            if isinstance(found[""], Exception):
                self._discard(package)
                self._failed(to, found[""])
            else:
                to.before(package.weight, count, hand_over)
        self.batch.start({"": package.close}, lambda done, total: self.page.progress.set(
            f"{to.name} : bientôt prêt", count, count), closed)

    def _failed(self, to: Destination, error: Exception) -> None:
        full = isinstance(error, OSError) and error.errno == errno.ENOSPC
        self.page.questions.tell(to.name, f"{to.nothing}.",
                                 "Il n'y a plus assez de place sur ce disque." if full else str(error))

    def _tidy(self) -> None:
        """Those of some days ago go."""
        if not self.folder.is_dir():
            return
        for old in self.folder.iterdir():
            if old.is_dir() and time.time() - old.stat().st_mtime > KEPT_DAYS * 86400:
                shutil.rmtree(old, ignore_errors=True)


def _one(frontier: Frontier, production: Production, piece: Piece, name: str, package: Package) -> None:
    package.add(name, frontier.pass_out(production, piece))


__all__ = ["Lot", "Sending"]
