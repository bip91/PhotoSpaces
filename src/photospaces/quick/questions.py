"""Questions to the person: a name, a confirmation, a message.

A question goes out by ``ask`` (AskDialog.qml shows it) and comes back by
``answer(token, yes, text)``; what to do then is kept here by token.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, Signal, Slot


class Questions(QObject):
    # token, kind (« name », « confirm », « message »), title, text, detail,
    # the yes button, the no button, the name proposed.
    ask = Signal(int, str, str, str, str, str, str, str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._then: dict[int, Callable[[bool, str], None]] = {}
        self._token = 0

    def question(self, kind: str, title: str, text: str, detail: str, yes: str, no: str,
                 value: str, then: Callable[[bool, str], None]) -> None:
        self._token += 1
        self._then[self._token] = then
        self.ask.emit(self._token, kind, title, text, detail, yes, no, value)

    def confirm(self, title: str, text: str, detail: str, yes: str, no: str,
                then: Callable[[], None]) -> None:
        self.question("confirm", title, text, detail, yes, no, "",
                      lambda ok, _: then() if ok else None)

    def name(self, title: str, label: str, value: str, yes: str,
             then: Callable[[str], None]) -> None:
        self.question("name", title, label, "", yes, "Ne rien faire", value,
                      lambda ok, text: then(text) if ok and text else None)

    def tell(self, title: str, text: str, detail: str = "") -> None:
        self.question("message", title, text, detail, "Fermer", "", "", lambda *_: None)

    @Slot(int, bool, str)
    def answer(self, token: int, yes: bool, text: str) -> None:
        then = self._then.pop(token, None)
        if then is not None:
            then(yes, text.strip())
