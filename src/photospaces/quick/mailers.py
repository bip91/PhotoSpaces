"""The person's mail program, and how to open a new message in it with files attached.

There is no common way: « mailto: » attaches nothing. Each program one knows how to ask is
a ``Mailer``; the system says which one she uses. One that is not known is not guessed at:
a message opened without its photos would be worse than none.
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

from PySide6.QtCore import QProcess


class Mailer:
    """``command``: what starts it; ``kept_apart``: its name for the system's portals, if it
    is a snap or a Flatpak, which reads only what is lent to it (quick/lending)."""

    name = ""

    def __init__(self, command: Sequence[str], kept_apart: str = "") -> None:
        self.command, self.kept_apart = list(command), kept_apart

    @staticmethod
    def recognises(entry: str) -> bool:
        """``entry``: the program's desktop entry, « org.mozilla.Thunderbird.desktop »."""
        raise NotImplementedError

    def arguments(self, files: Sequence[Path]) -> list[str]:
        raise NotImplementedError

    def compose(self, files: Sequence[Path]) -> bool:
        program, *more = [*self.command, *self.arguments(files)]
        return QProcess.startDetached(program, more)[0]


class Thunderbird(Mailer):
    name = "Thunderbird"

    @staticmethod
    def recognises(entry: str) -> bool:
        return "thunderbird" in entry.lower()

    def arguments(self, files):
        # Commas part the files, quotes hold them: both encoded in the names.
        return ["-compose", f"attachment='{','.join('file://' + quote(str(f)) for f in files)}'"]


MAILERS = (Thunderbird,)


def the_mailer() -> Mailer | None:
    """The one that opens the person's « mailto: » links, if one knows how to ask it."""
    if not sys.platform.startswith("linux"):
        return None  # Windows, macOS: to come, tried on a real one.
    try:
        entry = subprocess.run(["xdg-mime", "query", "default", "x-scheme-handler/mailto"],
                               capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return mailer_of(entry, entry_folders())


def entry_folders() -> list[Path]:
    home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    shared = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [Path(d) / "applications" for d in (home, *shared.split(":")) if d] + \
        [Path("/var/lib/snapd/desktop/applications")]


def mailer_of(entry: str, folders: Sequence[Path]) -> Mailer | None:
    cls = next((c for c in MAILERS if entry and c.recognises(entry)), None)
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


__all__ = ["Mailer", "Thunderbird", "mailer_of", "the_mailer"]
