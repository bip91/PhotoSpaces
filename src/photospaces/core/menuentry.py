"""The application in the desktop's menu, on Linux: an entry and an icon in the person's own
folders (~/.local/share), as the desktops share them (freedesktop.org), nothing else. Put there
only when asked: an AppImage does not do it alone. On Windows, the installer does."""

from __future__ import annotations

import os
import shlex
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path

NAME = "photospaces"  # The window says the same (setDesktopFileName): one icon in the bar, not two.


class MenuEntry:
    """By default, none: nothing to offer."""

    possible = False

    @property
    def program(self) -> Path | None:
        """What the entry opens; None: no entry, or its program is no longer there."""
        return None

    @property
    def is_ours(self) -> bool:
        """It opens this copy."""
        return False

    def add(self) -> None:
        raise NotImplementedError

    def remove(self) -> None:
        raise NotImplementedError

    def follow(self) -> None:
        """The program was moved since: the entry opens it where it is now."""


class DesktopEntry(MenuEntry):
    possible = True

    def __init__(self, command: Sequence[str], template: Path, icon: Path, share: Path | None = None) -> None:
        """``template``: the entry, but for « {exec} »."""
        share = share or Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        self.command, self.template, self.icon = list(command), template, icon
        self.file = share / "applications" / f"{NAME}.desktop"
        self.theme = share / "icons" / "hicolor"
        self.icon_file = self.theme / "scalable" / "apps" / f"{NAME}.svg"

    def _said(self) -> dict[str, str]:
        try:
            lines = self.file.read_text("utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            return {}
        return dict(line.split("=", 1) for line in lines if "=" in line)

    @property
    def program(self) -> Path | None:
        said = self._said()
        try:
            named = said["TryExec"].replace("\\\\", "\\") if "TryExec" in said else shlex.split(said.get("Exec", ""))[0]
        except (ValueError, IndexError):
            return None
        found = shutil.which(named)
        return Path(found) if found else None

    @property
    def is_ours(self) -> bool:
        return self.program == Path(self.command[0])

    def add(self) -> None:
        for file in (self.file, self.icon_file):
            file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.icon, self.icon_file)
        os.utime(self.theme)  # The desktops look again at a folder of icons that changed.
        opens = " ".join(map(_quoted, self.command))
        if "%" in self.command[0]:  # GNOME looks for the program before it reads « %% ».
            opens = "env " + opens
        text = self.template.read_text("utf-8").replace("{exec}", opens)
        # « TryExec »: the menu does not show it once its file is deleted.
        text = text.rstrip() + "\nTryExec=" + self.command[0].replace("\\", "\\\\") + "\n"
        partial = self.file.with_suffix(".partiel")
        partial.write_text(text, "utf-8")
        partial.replace(self.file)

    def remove(self) -> None:
        self.file.unlink(missing_ok=True)
        self.icon_file.unlink(missing_ok=True)

    def follow(self) -> None:
        if self.file.exists() and self.program is None:
            self.add()


def _quoted(word: str) -> str:
    """As an entry's « Exec » wants it: the quotes' own escapes, then those of any text."""
    for mark in '\\"`$':
        word = word.replace(mark, "\\" + mark)
    return '"' + word.replace("\\", "\\\\").replace("%", "%%") + '"'


def menu_entry(command: Sequence[str], template: Path, icon: Path) -> MenuEntry:
    """This system's."""
    return DesktopEntry(command, template, icon) if sys.platform.startswith("linux") else MenuEntry()


__all__ = ["NAME", "DesktopEntry", "MenuEntry", "menu_entry"]
