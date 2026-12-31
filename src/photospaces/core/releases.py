"""New versions (docs/10-publier.md): those published on the project's page, and how this copy
of the application becomes one of them. Only what is published counts: neither a draft nor a
mere tag. Nothing is said of the person nor of her photos: the list is asked for, like any page.

How it was installed decides (``Installation``): an AppImage replaces its own file; from its
sources, or where it is not known how, a new version is only said. No Qt.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from photospaces import SITE, __version__, packaged

from .download import download
from .online import fetch_url

ASKED = SITE.replace("https://github.com/", "https://api.github.com/repos/") + "/releases?per_page=20"
NUMBER = re.compile(r"v?(\d+)\.(\d+)(?:\.(\d+))?")

Version = tuple[int, int, int]


def version_of(said: str) -> Version | None:
    """« v0.9.1 »; None: not one of our numbers."""
    found = NUMBER.fullmatch(said.strip())
    return tuple(int(n or 0) for n in found.groups()) if found else None


def written(version: Version) -> str:
    return ".".join(map(str, version))


THIS = version_of(__version__)


@dataclass(frozen=True)
class File:
    name: str
    url: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Release:
    version: Version
    notes: str  # What changes, as its page says it.
    page: str
    files: tuple[File, ...] = ()

    @property
    def number(self) -> str:
        return written(self.version)

    def file(self, name: str) -> File | None:
        return next((f for f in self.files if f.name == name), None)


def read(answer: bytes) -> list[Release]:
    """Those published, the newest first."""
    found = []
    for said in json.loads(answer):
        version = version_of(said.get("tag_name") or "")
        if version is None or said.get("draft"):
            continue
        files = tuple(File(a["name"], a["browser_download_url"], a["size"], a["digest"].removeprefix("sha256:"))
                      for a in said.get("assets", ()) if (a.get("digest") or "").startswith("sha256:")
                      and a["browser_download_url"].startswith(SITE + "/"))
        found.append(Release(version, said.get("body") or "", f"{SITE}/releases/tag/{said['tag_name']}", files))
    return sorted(found, key=lambda r: r.version, reverse=True)


def newer(fetch: Callable[[str, dict], bytes] = fetch_url, than: Version = THIS) -> Release | None:
    """The last one published, if it is after this one."""
    last = next(iter(read(fetch(ASKED, {"Accept": "application/vnd.github+json"}))), None)
    return last if last is not None and last.version > than else None


class Installation:
    """This copy: by default, one that cannot replace itself."""

    def file(self, release: Release) -> File | None:
        """What it would take; None: the person goes to the page."""
        return None

    def take(self, release: Release, progress: Callable[[int], None] | None = None) -> None:
        """Become ``release``, at the next start (in a worker thread)."""
        raise NotImplementedError

    @property
    def previous(self) -> Version | None:
        """The one it was before, if it can be taken again."""
        return None

    def go_back(self) -> None:
        raise NotImplementedError


class AppImage(Installation):
    """One file, replaced where it is and under its own name: a menu or a shortcut still finds it.
    The one before is kept in ``kept``, alone."""

    name = "Phototheque-x86_64.AppImage"  # As published (packaging/appimage.sh).

    def __init__(self, path: Path, kept: Path, opener: Callable | None = None) -> None:
        self.path, self.kept, self.opener = path, kept, opener

    def file(self, release: Release) -> File | None:
        return release.file(self.name) if self._can_replace() else None

    def _can_replace(self) -> bool:
        return self.path.is_file() and os.access(self.path.parent, os.W_OK)

    def take(self, release: Release, progress: Callable[[int], None] | None = None) -> None:
        wanted = self.file(release)
        if wanted is None:
            raise OSError(f"{self.path}: cannot be replaced")
        fresh = self.path.with_name(f".{self.path.name}.{release.number}")
        try:
            download(wanted.url, fresh, wanted.sha256, self.opener, progress)
            fresh.chmod(self.path.stat().st_mode | 0o100)
            self._try(fresh, release)
            self._keep(THIS)
            os.replace(fresh, self.path)  # What runs keeps the file it opened.
        finally:
            fresh.unlink(missing_ok=True)

    @staticmethod
    def _try(file: Path, release: Release) -> None:
        """It starts on this computer, and is what it says, before anything is replaced."""
        try:
            said = subprocess.run([str(file), "--version"], capture_output=True, text=True, timeout=120,
                                  env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
        except (OSError, subprocess.SubprocessError) as error:
            raise OSError(f"the new version does not start here: {error}") from error
        if said.returncode or version_of(said.stdout) != release.version:
            raise OSError(f"the new version does not start here: {said.stderr.strip()[-300:] or said.stdout.strip()[-300:]}")

    def _keep(self, version: Version) -> None:
        self.kept.mkdir(parents=True, exist_ok=True)
        there = self.kept / f"{written(version)}.AppImage"
        partial = there.with_suffix(".partiel")
        shutil.copy2(self.path, partial)
        partial.replace(there)
        for old in self._all_kept():
            if old != there:
                old.unlink()

    def _all_kept(self) -> list[Path]:
        return [f for f in self.kept.glob("*.AppImage") if version_of(f.stem)] if self.kept.is_dir() else []

    @property
    def previous(self) -> Version | None:
        return max((version_of(f.stem) for f in self._all_kept()), default=None) if self._can_replace() else None

    def go_back(self) -> None:
        there = self.kept / f"{written(self.previous)}.AppImage"
        fresh = self.path.with_name(f".{self.path.name}.partiel")
        try:
            shutil.copy2(there, fresh)
            os.replace(fresh, self.path)
        finally:
            fresh.unlink(missing_ok=True)
        there.unlink()


def installation(data_dir: Path) -> Installation:
    """How this copy came here."""
    file = packaged.appimage()
    return AppImage(file, data_dir / "version précédente") if file is not None else Installation()


__all__ = ["THIS", "AppImage", "File", "Installation", "Release", "Version", "installation", "newer", "read", "version_of", "written"]
