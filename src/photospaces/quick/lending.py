"""Files lent to an application kept apart (a snap, a Flatpak: Ubuntu's Thunderbird).

What is pasted is not the files but where they are; such an application may not read there
(nor in /tmp: it has its own). Linux has a door for it, the « FileTransfer » portal: we show
it the files opened, it gives a key for the clipboard, and who pastes gets them by that key.
Tried on 2026-12-31 with the snap of Thunderbird: files in our cache are read. When one
knows to whom they go (a message to open), they are lent to that one alone (``lend_to``).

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

    def lend_to(self, application: str, files: Sequence[Path]) -> list[Path]:
        """Where ``application`` (« snap.thunderbird ») reads them, until the session ends;
        none if one of them cannot be lent."""
        place = self._call("GetMountPoint", of="Documents")
        if not place:
            return []
        shown = Path(os.fsdecode(bytes(place[0]).rstrip(b"\0")))
        lent = []
        for file in files:
            document = self._document(file)
            if document is None or self._call("GrantPermissions", document, application, ["read"],
                                              of="Documents") is None:
                return []
            lent.append(shown / document / file.name)
        return lent

    def _document(self, file: Path) -> str | None:
        from PySide6.QtDBus import QDBusUnixFileDescriptor
        try:
            fd = os.open(file, os.O_RDONLY)
        except OSError:
            return None
        try:  # The same document for the same file; not kept after the session.
            added = self._call("Add", QDBusUnixFileDescriptor(fd), True, False, of="Documents")
        finally:
            os.close(fd)
        return added[0] if added else None

    @staticmethod
    def _call(method: str, *args, of: str = "FileTransfer") -> list | None:
        """The portal's answer; None if there is none."""
        try:
            from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage
        except ImportError:
            return None
        message = QDBusMessage.createMethodCall(
            "org.freedesktop.portal.Documents", "/org/freedesktop/portal/documents",
            f"org.freedesktop.portal.{of}", method)
        message.setArguments(list(args))
        answer = QDBusConnection.sessionBus().call(message, QDBus.CallMode.Block, WAIT_MS)
        return answer.arguments() if answer.type() == QDBusMessage.MessageType.ReplyMessage else None


__all__ = ["Lending"]
