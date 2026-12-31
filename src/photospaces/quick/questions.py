"""Questions to the person: a name, a confirmation, a message, a warning
before something leaves the machine, a choice in a list.

A question goes out by ``ask`` (AskDialog.qml shows it) and comes back by
``answer(token, yes, text)``; what to do then is kept here by token.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Property, QObject, Signal, Slot


class Questions(QObject):
    # token, kind (« name », « confirm », « offer », « message », « warn », « choose »), title,
    # text, detail, the yes button, the no button, the name proposed (« choose »: the
    # choices, one a line; it answers the number of the one chosen).
    ask = Signal(int, str, str, str, str, str, str, str)
    knownChanged = Signal()
    answered = Signal()  # What it asked for is done, or begun.

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._then: dict[int, Callable[[bool, str], None]] = {}
        self._token = 0
        self._blank = False
        self._known: list[str] = []  # A name's question: the names offered while typing.

    def question(self, kind: str, title: str, text: str, detail: str, yes: str, no: str,
                 value: str, then: Callable[[bool, str], None]) -> None:
        self._token += 1
        self._then[self._token] = then
        self.ask.emit(self._token, kind, title, text, detail, yes, no, value)

    @property
    def waiting(self) -> bool:
        """Something is asked now."""
        return bool(self._then)

    def confirm(self, title: str, text: str, detail: str, yes: str, no: str,
                then: Callable[[], None]) -> None:
        self.question("confirm", title, text, detail, yes, no, "",
                      lambda ok, _: then() if ok else None)

    def offer(self, title: str, text: str, detail: str, yes: str, no: str, then: Callable[[], None]) -> None:
        """As ``confirm``, for what takes nothing away: its button is not the trash's red."""
        self.question("offer", title, text, detail, yes, no, "", lambda ok, _: then() if ok else None)

    def name(self, title: str, label: str, value: str, yes: str,
             then: Callable[[str], None], known: list[str] | None = None, blank: bool = False,
             detail: str = "", lines: bool = False) -> None:
        """A name to type; ``known``: names offered while typing (the dialog
        completes from them). ``blank``: nothing written is an answer; ``lines``: several may be."""
        self._blank = blank
        self._known = list(known or [])
        self.knownChanged.emit()
        self.question("text" if lines else "name", title, label, detail, yes, "Ne rien faire", value,
                      lambda ok, text: then(text) if ok and (text or blank) else None)

    @Property("QVariantList", notify=knownChanged)
    def known(self):
        return self._known

    @Property(bool, notify=knownChanged)
    def blank(self) -> bool:
        return self._blank

    def warn(self, title: str, text: str, detail: str, yes: str, then: Callable[[bool], None]) -> None:
        """Before something leaves the machine; ``then(remember)``: « Ne plus me prévenir » ticked."""
        self.question("warn", title, text, detail, yes, "Ne rien envoyer", "",
                      lambda ok, text: then(text == "remember") if ok else None)

    def choose(self, title: str, text: str, choices: list[str], yes: str, then: Callable[[int], None]) -> None:
        """One of ``choices``; ``then(its number)``."""
        def chosen(ok: bool, answer: str) -> None:
            if ok and answer.isdigit() and int(answer) < len(choices):
                then(int(answer))
        self.question("choose", title, text, "", yes, "Ne rien faire",
                      "\n".join(c.replace("\n", " ") for c in choices), chosen)

    def tell(self, title: str, text: str, detail: str = "") -> None:
        self.question("message", title, text, detail, "Fermer", "", "", lambda *_: None)

    @Slot(int, bool, str)
    def answer(self, token: int, yes: bool, text: str) -> None:
        then = self._then.pop(token, None)
        if then is not None:
            then(yes, text.strip())
            self.answered.emit()
