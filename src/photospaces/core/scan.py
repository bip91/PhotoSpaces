"""Folder scanning, read-only."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from .elements import Element, make_element

TRASH_DIR_NAME = ".photospaces-trash"
PICASA = frozenset({".picasa.ini", "picasa.ini"})  # What Picasa keeps of a folder.


def _is_hidden(entry: os.DirEntry) -> bool:
    # Dot-files are hidden by the system convention (and hold our trash);
    # everything else is shown, images or not.
    return entry.name.startswith(".")


# What other programs keep beside a photo: XMP (darktable, digiKam, Lightroom…),
# ART, RawTherapee, DxO, ON1; an iPhone (its edits: IMG_1.AAE beside IMG_1.HEIC);
# a camera's small picture of its video (MAH1.THM beside MAH1.MP4, core/video).
SIDECARS = (".xmp", ".arp", ".pp3", ".dop", ".on1", ".aae", ".thm")


def accompanies(name: str, names: set[str]) -> bool:
    """A sidecar beside its photo (``IMG_1.JPG.xmp``, darktable's; ``IMG_1.xmp``
    beside an ``IMG_1.*``, Lightroom's; ``IMG_1_OK.JPG.out.arp``, the settings
    ART made ``IMG_1_OK.JPG`` with): it goes with the photo, it is not an
    element. ``names``: the folder's file names, lower case. A sidecar left
    alone (its photo gone) is shown, as any other file."""
    lower = name.lower()
    base, dot, extension = lower.rpartition(".")
    if not dot or f".{extension}" not in SIDECARS:
        return False
    if base in names or (base.endswith(".out") and base[:-4] in names):
        return True
    return any(other != lower and other.rpartition(".")[0] == base and not other.endswith(SIDECARS)
               for other in names)


def companions_of(photo: Path) -> list[Path]:
    """The sidecars that go with this photo (``accompanies``), and with it
    alone: an ``IMG_1.xmp`` that also serves an ``IMG_1.CR2`` still there
    stays where it is."""
    photo = Path(photo)
    try:
        names = {e.name for e in os.scandir(photo.parent) if e.is_file(follow_symlinks=False)}
    except OSError:
        return []
    lower = photo.name.lower()
    stem = lower.rpartition(".")[0]
    others = {n.lower() for n in names if not n.lower().endswith(SIDECARS)} - {lower}
    found = []
    for name in sorted(names):
        base, dot, extension = name.lower().rpartition(".")
        if not dot or f".{extension}" not in SIDECARS:
            continue
        if base in (lower, lower + ".out"):
            found.append(photo.parent / name)
        elif base == stem and not any(o.rpartition(".")[0] == stem for o in others):
            found.append(photo.parent / name)
    return found


def iter_files(root: Path, sidecars: list | None = None, notes: list | None = None) -> Iterator[tuple[Path, os.stat_result]]:
    """Yield every visible file under ``root``, but the sidecars that go with
    a photo (``accompanies``: put in ``sidecars`` if given); unreadable
    folders are skipped. ``notes``: given Picasa's own files (core/picasa)."""
    stack = [root]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as scanned:
                everything = list(scanned)
            entries = [e for e in everything if not _is_hidden(e)]
            if notes is not None:
                notes += [Path(e.path) for e in everything if e.name.lower() in PICASA]
        except OSError:
            continue
        names = None
        for entry in entries:
            try:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    if entry.name.lower().endswith(SIDECARS):
                        if names is None:
                            names = {e.name.lower() for e in entries}
                        if accompanies(entry.name, names):
                            if sidecars is not None:
                                sidecars.append(Path(entry.path))
                            continue
                    yield Path(entry.path), entry.stat(follow_symlinks=False)
            except OSError:
                continue


def scan(root: Path, *, read_dates: bool = True) -> list[Element]:
    """List the elements of a folder tree. Never writes anything."""
    root = Path(root).resolve()
    return [
        make_element(path, root, stat=st, read_date=read_dates)
        for path, st in iter_files(root)
    ]
