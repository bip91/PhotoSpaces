"""Where the person writes her messages (« Joindre à un courriel »), and how photos get there.

There is no common way: « mailto: » attaches nothing. Each is a ``Mailer``: a ``Program``
installed here, which attaches the files, or a ``WebPage`` in the browser, where she pastes
them; an account one connects to, which would hold a draft ready, is to come (docs/08).
"""

from __future__ import annotations

import configparser
import os
import shlex
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from urllib.parse import quote

from PySide6.QtCore import QMimeData, QProcess, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication

from photospaces.quick.lending import Lending
from photospaces.quick.pages import MOST, page_of
from photospaces.quick.text import number


class Undelivered(Exception):
    """It could not take them; says why, in the person's words."""


class Mailer:
    """Where the person writes her messages, and how photos get there."""

    key = ""
    name = ""
    label = ""  # In the list she chooses from.
    most = 0  # So many photos at a time; 0: no limit of its own.

    def before(self, count: int) -> str:
        """What she has to do herself, said before; "": nothing."""
        return ""

    def compose(self, files: Sequence[Path]) -> str:
        """Open a new message with them; what to say of it."""
        raise NotImplementedError


class Program(Mailer):
    """Installed here. ``command``: what starts it; ``kept_apart``: its name for the
    system's portals, if it is a snap or a Flatpak, which reads only what is lent to it."""

    def __init__(self, command: Sequence[str], kept_apart: str = "", lending: Lending | None = None) -> None:
        self.command, self.kept_apart = list(command), kept_apart
        self.lending = lending or Lending()
        self.label = f"Dans {self.name}, sur cet ordinateur"

    @staticmethod
    def recognises(entry: str) -> bool:
        """``entry``: the program's desktop entry, « org.mozilla.Thunderbird.desktop »."""
        raise NotImplementedError

    def arguments(self, files: Sequence[Path]) -> list[str]:
        raise NotImplementedError

    def start(self, files: Sequence[Path]) -> bool:
        program, *more = [*self.command, *self.arguments(files)]
        return QProcess.startDetached(program, more)[0]

    def compose(self, files) -> str:
        readable = self.lending.lend_to(self.kept_apart, files) if self.kept_apart else list(files)
        if not readable:
            raise Undelivered(f"{self.name} n'a pas le droit de lire les photos préparées.")
        if not self.start(readable):
            raise Undelivered(f"{self.name} ne s'est pas ouvert.")
        joined = "la photo jointe" if len(files) == 1 else f"les {number(len(files))} photos jointes"
        return f"Un message s'ouvre dans {self.name}, avec {joined}."


class Thunderbird(Program):
    key = "thunderbird"
    name = "Thunderbird"

    @staticmethod
    def recognises(entry: str) -> bool:
        return "thunderbird" in entry.lower()

    def arguments(self, files):
        # Commas part the files, quotes hold them: both encoded in the names.
        return ["-compose", f"attachment='{','.join('file://' + quote(str(f)) for f in files)}'"]


class WebPage(Mailer):
    """In the browser: its address opens a new message, but nothing can be attached to it
    from outside. The photos wait in the clipboard, as a little page and nothing else: given
    files too, Firefox shows a page the first of them only, and hides the rest (seen
    2026-12-31, version 150)."""

    most = MOST
    address = ""  # Says nothing of the photos.

    def __init__(self) -> None:
        self.label = f"Dans {self.name}, sur Internet"

    def before(self, count: int) -> str:
        them, there = ("Votre photo est prête", "elle y sera") if count == 1 else \
            (f"Vos {number(count)} photos sont prêtes", "elles y seront")
        return (f"{them}. {self.name} va s'ouvrir sur un nouveau message : cliquez dans le texte du message, "
                f"puis choisissez « Coller » (Ctrl+V), {there}.")

    def go(self) -> bool:
        return QDesktopServices.openUrl(QUrl(self.address))

    def compose(self, files) -> str:
        data = QMimeData()
        data.setHtml(page_of(files))
        QGuiApplication.clipboard().setMimeData(data)
        if not self.go():
            raise Undelivered("Votre navigateur ne s'est pas ouvert.")
        return "Dans le message, choisissez « Coller » (Ctrl+V)."


class Gmail(WebPage):
    key = "gmail"
    name = "Gmail"
    address = "https://mail.google.com/mail/?view=cm&fs=1"


class OutlookCom(WebPage):
    key = "outlook.com"
    name = "Outlook.com"
    address = "https://outlook.live.com/mail/0/deeplink/compose"


PROGRAMS = (Thunderbird,)


def name_of(key: str) -> str:
    """The mailer kept, by its key; « » if none."""
    return next((m.name for m in (*PROGRAMS, Gmail, OutlookCom) if m.key == key), "")


def the_mailers() -> list[Mailer]:
    """Those the person may choose from: her program first, if one knows how to ask it."""
    program = the_program()
    return [*([program] if program is not None else []), Gmail(), OutlookCom()]


def the_program() -> Program | None:
    """The one that opens the person's « mailto: » links, if one knows how to ask it."""
    if not sys.platform.startswith("linux"):
        return None  # Windows, macOS: to come, tried on a real one.
    try:
        entry = subprocess.run(["xdg-mime", "query", "default", "x-scheme-handler/mailto"],
                               capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return program_of(entry, entry_folders())


def entry_folders() -> list[Path]:
    home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    shared = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [Path(d) / "applications" for d in (home, *shared.split(":")) if d] + \
        [Path("/var/lib/snapd/desktop/applications")]


def program_of(entry: str, folders: Sequence[Path]) -> Program | None:
    cls = next((c for c in PROGRAMS if entry and c.recognises(entry)), None)
    path = next((f / entry for f in folders if (f / entry).is_file()), None)
    if cls is None or path is None:
        return None
    read = configparser.RawConfigParser(strict=False)
    read.optionxform = str
    try:
        read.read(path, encoding="utf-8")
        said = read["Desktop Entry"]
        # Without what stands for the link (« %u », a Flatpak's « @@u %u @@ »).
        command = [w for w in shlex.split(said["Exec"]) if not w.startswith(("%", "@@"))]
    except (configparser.Error, KeyError, ValueError, OSError):
        return None
    snap = said.get("X-SnapInstanceName")
    return cls(command, f"snap.{snap}" if snap else said.get("X-Flatpak", "")) if command else None


__all__ = ["Gmail", "Mailer", "OutlookCom", "Thunderbird", "Undelivered", "WebPage", "name_of", "program_of", "the_mailers"]
