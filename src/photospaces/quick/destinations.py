"""Where photos go (docs/08): a ``Destination`` says its words, the size of picture that
suits it, whether it can take any now, and how it hands over the files made for it
(quick/sending). A new one is a class here, given to ``Sending``, and an action that names it.
"""

from __future__ import annotations

import base64
import html
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QMimeData, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QImage

from photospaces.quick.lending import Lending
from photospaces.quick.mailers import Mailer, the_mailer
from photospaces.quick.text import number, plural


class Undelivered(Exception):
    """It could not take them; says why, in the person's words."""


class Destination:
    key = ""
    name = ""  # At the head of what is said of it.
    nothing = ""  # Said when nothing went there.
    side = 1600  # Fine on a screen, light in a message (~0,3 Mo, measured on 40 photos; 0,35 s each to make).

    def refusal(self) -> str:
        """Why it can take nothing now, before any photo is made; "" if it can."""
        return ""

    def doubt(self, weight: int, count: int) -> str:
        """What to ask before handing over so much (bytes); "": nothing."""
        return ""

    def deposit(self, files: Sequence[Path], pictures: Sequence[bytes]) -> str:
        """Hand them over (``pictures``: what is in the files); what to say of it."""
        raise NotImplementedError


class ClipboardDestination(Destination):
    """« Copier », then « Coller » in another program. Each takes, of what is offered, the
    kind it knows: files (a folder), a little page with the pictures in it (a message:
    Thunderbird pastes no file), a picture when there is one (a drawing, a text)."""

    key = "clipboard"
    name = "Copier"
    nothing = "Rien n'a été copié"
    IN_A_PAGE = 20  # No more photos than that in the little page: it is held in memory.
    SHOWN_AT = 640  # Their longest side there, on the screen; the picture itself is whole.

    def __init__(self, lending: Lending) -> None:
        self.lending = lending

    def deposit(self, files, pictures) -> str:
        urls = [QUrl.fromLocalFile(str(f)) for f in files]
        data = QMimeData()
        data.setUrls(urls)
        # The file managers that do not read the list alone (Caja, Nemo).
        data.setData("x-special/gnome-copied-files",
                     "\n".join(["copy", *(bytes(u.toEncoded()).decode() for u in urls)]).encode())
        for format, key in self.lending.lend(files).items():
            data.setData(format, key)
        if len(pictures) <= self.IN_A_PAGE:
            data.setHtml("\n".join(map(self._in_page, files, pictures)))
        if len(pictures) == 1:
            data.setImageData(QImage.fromData(pictures[0]))
        QGuiApplication.clipboard().setMimeData(data)
        if len(files) == 1:
            return "1 photo copiée : choisissez « Coller » là où vous la voulez."
        return f"{number(len(files))} photos copiées : choisissez « Coller » là où vous les voulez."

    def _in_page(self, file: Path, picture: bytes) -> str:
        """The picture itself, not where it is: nothing more to read."""
        size = QImage.fromData(picture).size()
        if max(size.width(), size.height()) > self.SHOWN_AT:
            size = size.scaled(self.SHOWN_AT, self.SHOWN_AT, Qt.AspectRatioMode.KeepAspectRatio)
        return (f'<p><img src="data:image/jpeg;base64,{base64.b64encode(picture).decode()}" '
                f'alt="{html.escape(file.stem)}" width="{size.width()}" height="{size.height()}"></p>')


class MailDestination(Destination):
    """« Joindre à un courriel »: a new message, in the person's own mail program, the
    photos attached. Nothing leaves by itself: she writes to whom, and sends."""

    key = "mail"
    name = "Joindre à un courriel"
    nothing = "Rien n'a été joint"
    # Most mail services refuse above 20 to 25 Mo, counted once encoded (a third more).
    HEAVY = 18_000_000

    def __init__(self, lending: Lending) -> None:
        self.lending = lending
        self.find = the_mailer  # Asked each time: she may change program. (Tests: their own.)
        self._mailer: Mailer | None = None

    def refusal(self) -> str:
        self._mailer = self.find()
        return "" if self._mailer is not None else (
            "Je ne sais pas ouvrir votre messagerie avec des photos déjà jointes.\n"
            "Choisissez plutôt « Copier », puis « Coller » dans votre message.")

    def doubt(self, weight: int, count: int) -> str:
        return "" if weight <= self.HEAVY else (
            f"Ces {plural(count, 'photo')} pèsent {weight // 1_000_000} Mo : beaucoup de messageries refusent "
            "un message aussi lourd. Mieux vaut en faire plusieurs.")

    def deposit(self, files, pictures) -> str:
        mailer = self._mailer
        readable = self.lending.lend_to(mailer.kept_apart, files) if mailer.kept_apart else list(files)
        if not readable:
            raise Undelivered(f"{mailer.name} n'a pas le droit de lire les photos préparées.")
        if not mailer.compose(readable):
            raise Undelivered(f"{mailer.name} ne s'est pas ouvert.")
        joined = "la photo jointe" if len(files) == 1 else f"les {number(len(files))} photos jointes"
        return f"Un message s'ouvre dans {mailer.name}, avec {joined}."


__all__ = ["ClipboardDestination", "Destination", "MailDestination", "Undelivered"]
