"""Files lent to an application kept apart (a snap, a Flatpak: Ubuntu's Thunderbird).

What is pasted is not the files but where they are; such an application may not read there
(nor in /tmp: it has its own). Linux has a door for it, the « FileTransfer » portal: we show
it the files opened, it gives a key for the clipboard, and who pastes gets them by that key.
Tried on 2026-12-31 with the snap of Thunderbird: files in our cache are read.

Elsewhere, or without the portal, nothing is lent: the list of files is enough.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path

MIMES = ("application/vnd.portal.filetransfer", "application/vnd.portal.files")  # The second: older ones.
AT_ONCE = 16  # So many files a message may carry.
WAIT_MS = 2000


class Lending:
    """One loan at a time, as the clipboard holds one copy; it lasts as long as the application."""

    def __init__(self) -> None:
        self._key = ""

    def lend(self, files: Sequence[Path]) -> dict[str, bytes]:
        """What to add to the clipboard, by format; nothing if it cannot be done."""
        if not sys.platform.startswith("linux"):
            return {}
        if self._key:
            self._call("StopTransfer", self._key)
            self._key = ""
        # Not « autostop »: what is copied can be pasted several times.
        started = self._call("StartTransfer", {"autostop": False})
        if not started:
            return {}
        key = started[0]
        for k in range(0, len(files), AT_ONCE):
            if self._add(key, files[k:k + AT_ONCE]) is None:
                self._call("StopTransfer", key)
                return {}
        self._key = key
        return dict.fromkeys(MIMES, key.encode())

    def _add(self, key: str, files: Sequence[Path]) -> list | None:
        from PySide6.QtCore import QMetaType
        from PySide6.QtDBus import QDBusArgument, QDBusUnixFileDescriptor
        opened: list[int] = []
        try:
            given = QDBusArgument()
            given.beginArray(QMetaType.fromName(b"QDBusUnixFileDescriptor"))
            for file in files:
                opened.append(os.open(file, os.O_RDONLY))
                given << QDBusUnixFileDescriptor(opened[-1])  # Its own duplicate.
            given.endArray()
            return self._call("AddFiles", key, given, {})
        except OSError:
            return None
        finally:
            for fd in opened:
                os.close(fd)

    @staticmethod
    def _call(method: str, *args) -> list | None:
        """The portal's answer; None if there is none."""
        try:
            from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage
        except ImportError:
            return None
        message = QDBusMessage.createMethodCall(
            "org.freedesktop.portal.Documents", "/org/freedesktop/portal/documents",
            "org.freedesktop.portal.FileTransfer", method)
        message.setArguments(list(args))
        answer = QDBusConnection.sessionBus().call(message, QDBus.CallMode.Block, WAIT_MS)
        return answer.arguments() if answer.type() == QDBusMessage.MessageType.ReplyMessage else None


__all__ = ["Lending"]
