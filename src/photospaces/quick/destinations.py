"""Where photos go (docs/08): a ``Destination`` says its words, the size of picture that
suits it, whether it can take any now, and how it hands over the files made for it
(quick/sending). A new one is a class here, given to ``Sending``, and an action that names it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import QMimeData, QUrl
from PySide6.QtGui import QGuiApplication, QImage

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
        if len(pictures) <= MOST:
            data.setHtml(page_of(files, pictures))
        if len(pictures) == 1:
            data.setImageData(QImage.fromData(pictures[0]))
        QGuiApplication.clipboard().setMimeData(data)
        if len(files) == 1:
            return "1 photo copiée : choisissez « Coller » là où vous la voulez."
        return f"{number(len(files))} photos copiées : choisissez « Coller » là où vous les voulez."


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
        self.find = the_mailers  # Asked each time: she may change program. (Tests: their own.)
        self._mailer: Mailer | None = None

    def prepare(self, count: int, go) -> None:
        kept = self.page.settings.value(self.SETTING, "")
        self._mailer = next((m for m in self.find() if m.key == kept), None)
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

    def deposit(self, files, pictures) -> str:
        return self._mailer.compose(files, pictures)


__all__ = ["ClipboardDestination", "Destination", "MailDestination", "Undelivered"]
