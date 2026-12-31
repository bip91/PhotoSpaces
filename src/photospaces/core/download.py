"""A file from the Web, whole and the one expected, or nothing. No Qt."""

from __future__ import annotations

import hashlib
import urllib.request
from collections.abc import Callable
from pathlib import Path


class Stopped(Exception):
    """Raised by ``progress`` to give up."""


def download(url: str, to: Path, sha256: str, opener: Callable | None = None,
             progress: Callable[[int], None] | None = None) -> None:
    """``to`` replaced once the file is whole and its fingerprint is ``sha256`` (« .partiel »
    until then): a broken download leaves nothing behind. ``progress``: the bytes of each piece."""
    partial = to.with_name(to.name + ".partiel")
    digest = hashlib.sha256()
    try:
        with (opener or urllib.request.urlopen)(url) as response, open(partial, "wb") as out:
            while chunk := response.read(1 << 16):
                digest.update(chunk)
                out.write(chunk)
                if progress:
                    progress(len(chunk))
        if digest.hexdigest() != sha256:
            raise OSError(f"{to.name}: not the expected file")
        partial.replace(to)
    finally:
        partial.unlink(missing_ok=True)


__all__ = ["Stopped", "download"]
