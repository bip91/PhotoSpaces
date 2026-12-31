"""What is made to go out, put together (docs/08, « Emballage »): a folder, a zip.

Filled one piece at a time, by any thread, under a temporary name (« .partiel »); it takes its
own only once whole, one not yet taken: never over anything. Given up, nothing is left.
No Qt.
"""

from __future__ import annotations

import os
import shutil
import threading
import zipfile
from pathlib import Path

PARTIAL = ".partiel"


def clean_name(name: str) -> str:
    """Without what some disks refuse (a USB key), nor a name hidden or one Windows cuts."""
    kept = "".join(c for c in name if c not in '/\\:*?"<>|' and c.isprintable())
    return kept.strip().strip(".").strip()[:100] or "Photos"


def free_name(folder: Path, name: str, extension: str) -> Path:
    """``folder/name.ext``, or « name (2).ext »…: never over a file already there."""
    folder.mkdir(parents=True, exist_ok=True)
    clean = clean_name(name)
    candidate, n = folder / f"{clean}{extension}", 1
    while candidate.exists() or candidate.with_name(candidate.name + PARTIAL).exists():
        n += 1
        candidate = folder / f"{clean} ({n}){extension}"
    return candidate


class Package:
    """Filled by ``add``, from any thread, one at a time; then ``close``, or ``discard``."""

    def __init__(self) -> None:
        self.weight = 0
        self.order: list[str] = []  # What is to go in, in its order: threads finish in any.
        self._names: set[str] = set()
        self._lock = threading.Lock()
        self._open = True
        self._broken: Exception | None = None

    def add(self, name: str, data: bytes) -> None:
        with self._lock:
            if self._broken is not None:  # The disk full, the server gone: not tried for each.
                raise self._broken
            if not self._open:
                raise ValueError("closed")  # Stopped meanwhile: nothing more goes in.
            try:
                self._put(name, data)
            except Exception as error:
                self._broken = error
                raise
            self._names.add(name)
            self.weight += len(data)

    def close(self) -> None:
        """Whole: under its own name."""
        with self._lock:
            self._open = False
            self._end()

    def discard(self) -> None:
        with self._lock:
            self._open = False
            self._drop()

    def _put(self, name: str, data: bytes) -> None:
        raise NotImplementedError

    def _end(self) -> None:
        raise NotImplementedError

    def _drop(self) -> None:
        """Nothing is left of it."""
        raise NotImplementedError


class LocalPackage(Package):
    """On this computer, or a disk of it: ``target``."""

    extension = ""

    def __init__(self, folder: Path, name: str) -> None:
        super().__init__()
        self.target = free_name(folder, name, self.extension)
        self.partial = self.target.with_name(self.target.name + PARTIAL)
        self._begin()

    def _begin(self) -> None:
        raise NotImplementedError

    def _end(self) -> None:
        if self.target.exists():  # Taken meanwhile.
            self.target = free_name(self.target.parent, self.target.name.removesuffix(self.extension), self.extension)
        os.rename(self.partial, self.target)


class FolderPackage(LocalPackage):
    def _begin(self) -> None:
        self.partial.mkdir()

    def _put(self, name, data) -> None:
        (self.partial / name).write_bytes(data)

    def _drop(self) -> None:
        shutil.rmtree(self.partial, ignore_errors=True)

    @property
    def files(self) -> list[Path]:
        """Once closed: what is in it, in ``order``."""
        return [self.target / n for n in self.order if n in self._names]


class ZipPackage(LocalPackage):
    """Photos do not get smaller in it: kept as they are, in one file."""

    extension = ".zip"

    def _begin(self) -> None:
        self._zip = zipfile.ZipFile(self.partial, "x", zipfile.ZIP_STORED)

    def _put(self, name, data) -> None:
        self._zip.writestr(name, data)

    def _end(self) -> None:
        self._zip.close()
        super()._end()

    def _drop(self) -> None:
        try:
            self._zip.close()
        except OSError:  # The disk full, or gone: what matters is that nothing stays.
            pass
        self.partial.unlink(missing_ok=True)


__all__ = ["FolderPackage", "LocalPackage", "Package", "ZipPackage", "clean_name", "free_name"]
