"""Where photos go (docs/08): a ``Destination`` says its words, the size of picture that
suits it, whether it can take any now, and how it hands over the files made for it
(quick/sending). A new one is a class here, given to ``Sending``, and an action that names it.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

from PySide6.QtCore import QMimeData, QUrl
from PySide6.QtGui import QGuiApplication, QImage

from photospaces.core.nextcloud import CloudFolder, Nextcloud
from photospaces.core.packaging import FolderPackage, LocalPackage, Package, ZipPackage, clean_name
from photospaces.core.production import Piece, file_names
from photospaces.quick.lending import Lending
from photospaces.quick.mailers import Mailer, Undelivered, the_mailers
from photospaces.quick.pages import MOST, page_of
from photospaces.quick.text import number, plural


class Destination:
    key = ""
    name = ""  # At the head of what is said of it.
    nothing = ""  # Said when nothing went there.
    side = 1600  # Fine on a screen, light in a message (~0,3 Mo, measured on 40 photos; 0,35 s each to make).

    def prepare(self, count: int, go: Callable[[], None]) -> None:
        """Before any photo is made: ask what must be, then ``go``; or say why not."""
        go()

    def before(self, weight: int, count: int, go: Callable[[], None]) -> None:
        """Once made (``weight``: bytes), before handing over: say or ask what must be, then ``go``."""
        go()

    def package(self, cache: Path) -> Package:
        """Where the photos made are put; by default in ``cache``, for a few days."""
        return FolderPackage(cache, uuid.uuid4().hex[:12])

    def names(self, pieces: Sequence[Piece], extension: str, named: bool) -> list[str]:
        return file_names(pieces, extension, named)

    def deposit(self, package: Package) -> str:
        """Hand it over, whole; what to say of it."""
        raise NotImplementedError


class ClipboardDestination(Destination):
    """« Copier », then « Coller » in another program. Each takes, of what is offered, the
    kind it knows: files (a folder), a little page with the pictures in it (a message:
    Thunderbird pastes no file), a picture when there is one (a drawing, a text).

    The plain list of files spoils the others (seen 2026-12-31): Firefox shows a page the first
    file only, LibreOffice piles the pictures up, SoftMaker writes the paths in the text. It is
    there only when it must be: nothing lent (no portal: Windows, macOS), or too many photos for
    a page. File managers read what is lent, or GNOME's own list."""

    key = "clipboard"
    name = "Copier"
    nothing = "Rien n'a été copié"

    def __init__(self, lending: Lending) -> None:
        self.lending = lending

    def deposit(self, package) -> str:
        files = package.files
        data, lent = self._offer(files)
        if len(files) <= MOST:
            data.setHtml(page_of(files))
        if not lent or len(files) > MOST:
            data.setUrls(_urls(files))
        if len(files) == 1:
            data.setImageData(QImage(str(files[0])))
        QGuiApplication.clipboard().setMimeData(data)
        if len(files) == 1:
            return "1 photo copiée : choisissez « Coller » là où vous la voulez."
        return f"{number(len(files))} photos copiées : choisissez « Coller » là où vous les voulez."


    def _offer(self, files: Sequence[Path]) -> tuple[QMimeData, bool]:
        """The files, for file managers; whether the portal lent them."""
        data = QMimeData()
        # Caja, Nemo, Thunar.
        data.setData("x-special/gnome-copied-files",
                     "\n".join(["copy", *(bytes(u.toEncoded()).decode() for u in _urls(files))]).encode())
        lent = self.lending.lend(files)
        for format, key in lent.items():
            data.setData(format, key)
        return data, bool(lent)

    def copy_file(self, file: Path) -> None:
        """One file that is no picture (a zip): the plain list is all a browser reads of it."""
        data, _ = self._offer([file])
        data.setUrls(_urls([file]))
        QGuiApplication.clipboard().setMimeData(data)


def _urls(files: Sequence[Path]) -> list[QUrl]:
    return [QUrl.fromLocalFile(str(f)) for f in files]


class MailDestination(Destination):
    """« Joindre à un courriel »: a new message where the person writes hers, with the
    photos. Nothing leaves by itself: she writes to whom, and sends. Asked once where."""

    key = "mail"
    name = "Joindre à un courriel"
    nothing = "Rien n'a été joint"
    SETTING = "mail/with"
    # Most mail services refuse above 20 to 25 Mo, counted once encoded (a third more).
    HEAVY = 18_000_000

    def __init__(self, page) -> None:
        self.page = page
        self.find = lambda: the_mailers(page.links)  # Asked each time: she may change program. (Tests: their own.)
        self._mailer: Mailer | None = None

    @property
    def kept(self) -> str:
        """The key of the one she chose; « »: not yet."""
        return self.page.settings.value(self.SETTING, "")

    def prepare(self, count: int, go) -> None:
        self._mailer = next((m for m in self.find() if m.key == self.kept), None)
        if self._mailer is None:
            self.choose(lambda: self.prepare(count, go))
        elif self._mailer.most and count > self._mailer.most:
            self.page.questions.tell(self.name, f"{self._mailer.name} ne peut recevoir que {self._mailer.most} photos "
                                     f"à la fois, et il y en a {number(count)}.", "Faites plusieurs messages.")
        else:
            go()

    def choose(self, then: Callable[[], None] = lambda: None) -> None:
        """« Où écrivez-vous vos courriels ? », kept."""
        mailers = self.find()

        def chosen(i: int) -> None:
            self.page.settings.setValue(self.SETTING, mailers[i].key)
            then()
        self.page.questions.choose("Votre messagerie", "Où écrivez-vous vos courriels ?",
                                   [m.label for m in mailers], "Continuer", chosen)

    def before(self, weight: int, count: int, go) -> None:
        questions = self.page.questions
        if weight > self.HEAVY:
            questions.confirm(self.name, f"Ces {plural(count, 'photo')} pèsent {weight // 1_000_000} Mo : beaucoup de "
                              "messageries refusent un message aussi lourd. Mieux vaut en faire plusieurs.", "",
                              "Continuer quand même", "Ne rien faire", lambda: self._said(count, go))
        else:
            self._said(count, go)

    def _said(self, count: int, go) -> None:
        if words := self._mailer.before(count):
            self.page.questions.confirm(self.name, words, "", f"Ouvrir {self._mailer.name}", "Ne rien faire", go)
        else:
            go()

    def deposit(self, package) -> str:
        return self._mailer.compose(package.files)


class FilesDestination(Destination):
    """Files to keep: called as the person says, numbered in the order shown (never by
    their files' names); ``done`` is told what was made."""

    size = "large"  # The first time (quick/sendwindow.SIZES).
    packaging: type[LocalPackage] = FolderPackage

    def __init__(self, folder: Path, title: str, side: int, done: Callable[[Package], None]) -> None:
        self.folder, self.title, self.side, self.done = folder, title, side, done

    def package(self, cache) -> Package:
        return self.packaging(self.folder, self.title)

    def names(self, pieces, extension, named) -> list[str]:
        width = max(3, len(str(len(pieces))))
        stem = clean_name(self.title)
        return [f"{stem} {k:0{width}}{extension}" for k in range(1, len(pieces) + 1)]

    def deposit(self, package) -> str:
        self.done(package)
        return ""


class FolderDestination(FilesDestination):
    """« Copier dans un dossier »: in a new one inside it, on a key, a disk."""

    key = "folder"
    name = "Copier dans un dossier"
    nothing = "Rien n'a été copié"


class ZipDestination(FilesDestination):
    """« Faire un fichier à joindre »: all in one file."""

    key = "zip"
    name = "Un seul fichier (zip)"
    nothing = "Aucun fichier n'a été fait"
    size = "mail"
    packaging = ZipPackage


class CloudDestination(FilesDestination):
    """« Envoyer sur un Nextcloud »: a folder there, and a link to it."""

    key = "cloud"
    name = "Envoyer par un lien"
    nothing = "Rien n'est en ligne"

    def __init__(self, cloud: Nextcloud, title: str, side: int, done, until: date, password: str) -> None:
        super().__init__(Path(), title, side, done)
        self.cloud, self.until, self.password = cloud, until, password

    def package(self, cache) -> Package:
        return CloudFolder(self.cloud, self.title, self.until, self.password)


__all__ = ["ClipboardDestination", "CloudDestination", "Destination", "FilesDestination", "FolderDestination", "MailDestination",
           "Undelivered", "ZipDestination"]
