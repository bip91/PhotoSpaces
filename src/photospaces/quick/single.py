"""One window for one photo library: started again, the application shows the one that is open,
and gives it the folders asked for. Each universe is on its own."""

from __future__ import annotations

import json
import os
from hashlib import sha1
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

REACHED_MS = 500
ANSWERED_MS = 10_000  # It may still be opening.
TOKEN = "XDG_ACTIVATION_TOKEN"  # Wayland: who was just clicked may bring a window to the front.


def name_of(data_dir: Path) -> str:
    return "photospaces-" + sha1(str(data_dir.resolve()).encode()).hexdigest()[:16]


class Unanswered(Exception):
    """It is open, and says nothing."""


def shown_already(name: str, folders: list[Path], wait_ms: int = ANSWERED_MS) -> bool:
    """Whether another one has it open: then its window was asked for."""
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(REACHED_MS):
        return False
    said = {"folders": [str(f.expanduser().absolute()) for f in folders], "token": os.environ.get(TOKEN, "")}
    socket.write(json.dumps(said).encode() + b"\n")
    socket.flush()
    if not socket.waitForReadyRead(wait_ms):
        raise Unanswered
    return True


class Single(QObject):
    asked = Signal(list, str)  # The folders, and the token to come to the front.

    def __init__(self, name: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        QLocalServer.removeServer(name)  # Left by one that crashed: nobody answered.
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._come)
        self._server.listen(name)

    def _come(self) -> None:
        while (socket := self._server.nextPendingConnection()) is not None:
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(socket.deleteLater)
            if socket.canReadLine():
                self._read(socket)

    def _read(self, socket: QLocalSocket) -> None:
        if not socket.canReadLine():
            return
        try:
            said = json.loads(bytes(socket.readLine().data()))
            folders, token = [Path(f) for f in said["folders"]], str(said["token"])
        except (ValueError, KeyError, TypeError):
            return
        socket.write(b"ok\n")
        socket.flush()
        self.asked.emit(folders, token)

    def close(self) -> None:
        self._server.close()


def bring_forward(window, token: str) -> None:
    if token:
        os.environ[TOKEN] = token  # Taken by Qt at the next request.
    if window.visibility() == window.Visibility.Minimized:
        window.showNormal()
    window.raise_()
    window.requestActivate()


__all__ = ["Single", "Unanswered", "bring_forward", "name_of", "shown_already"]
