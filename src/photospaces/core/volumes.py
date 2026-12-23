"""The disks a folder is on: a volume is known by its file system, not by its path.

A volume (engine/media) is a file system: a disk's partition, a memory card,
a network share. It is recognised by what the system says of it (its UUID,
the share's address), never by where it is mounted nor by a drive letter
(docs/01, « Modèle de données »): plugged elsewhere, it is the same volume.
A file's path is kept relative to the root of its file system, so opening a
folder, then its parent, gives each file the same identity.

Where a volume is mounted now is local to this device (``local_mount``). A
mount point inside an opened folder (a share mounted in ~/Images) is another
volume: its files are its own.

Read only: nothing is written on a disk to know it.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

# File systems reached through the network: known by their address.
NETWORK = {"nfs", "nfs4", "cifs", "smb3", "smbfs", "9p", "afs", "ceph", "glusterfs",
           "fuse.sshfs", "fuse.rclone", "davfs", "fuse.davfs2"}


@dataclass(frozen=True)
class Mount:
    """A file system mounted on this device, now."""

    path: Path  # Where its tree is seen.
    identity: str  # What it is, the same wherever it is mounted.
    name: str  # How to call it: its label, else its mount point's name.


def _unescape(text: str) -> str:
    """Mount points in mountinfo write spaces and the like as « \\040 »."""
    if "\\" not in text:
        return text
    out, i = [], 0
    while i < len(text):
        if text[i] == "\\" and i + 3 < len(text) and text[i + 1:i + 4].isdigit():
            out.append(chr(int(text[i + 1:i + 4], 8)))
            i += 4
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _by(folder: str) -> dict[str, str]:
    """/dev/disk/by-uuid or by-label: device → name."""
    found = {}
    try:
        for entry in os.scandir(folder):
            try:
                name = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), entry.name)
                found[os.path.realpath(entry.path)] = name
            except OSError:
                continue
    except OSError:
        pass
    return found


def parse_mountinfo(lines: Iterable[str], uuids: dict[str, str],
                    labels: dict[str, str], real: Callable[[str], str] = os.path.realpath) -> list[Mount]:
    """The mounts that /proc/self/mountinfo lists (``uuids``, ``labels``: device →
    its UUID, its label). Separate from the system, to be tested."""
    mounts = []
    for line in lines:
        before, _, after = line.partition(" - ")
        fields, tail = before.split(), after.split()
        if len(fields) < 5 or len(tail) < 2:
            continue
        root, point = _unescape(fields[3]), Path(_unescape(fields[4]))
        fstype, source = tail[0], _unescape(tail[1])
        within = "" if root == "/" else root  # A part of the file system (bind mount, btrfs subvolume).
        device = real(source) if source.startswith("/dev/") else ""
        if device and device in uuids:
            identity = f"uuid:{uuids[device]}{within}"
        elif fstype in NETWORK or fstype.startswith("fuse.") and ":" in source:
            identity = f"net:{source}{within}"
        else:  # Memory (tmpfs), overlays, devices without a UUID: known here, by their place.
            identity = f"{fstype}:{source}{within}@{point}"
        name = labels.get(device) or point.name or str(point)
        mounts.append(Mount(point, identity, name))
    return mounts


def _linux() -> list[Mount]:
    try:
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return [Mount(Path("/"), "root:/", "/")]
    return parse_mountinfo(lines, _by("/dev/disk/by-uuid"), _by("/dev/disk/by-label"))


def _windows() -> list[Mount]:  # pragma: no cover - tried on Windows only.
    import ctypes
    from ctypes import wintypes
    mounts = []
    for drive in os.listdrives():
        label = ctypes.create_unicode_buffer(261)
        serial = wintypes.DWORD()
        if not ctypes.windll.kernel32.GetVolumeInformationW(
                ctypes.c_wchar_p(drive), label, 261, ctypes.byref(serial), None, None, None, 0):
            continue
        mounts.append(Mount(Path(drive), f"serial:{serial.value:08X}", label.value or drive.rstrip("\\")))
    return mounts


def system_mounts() -> list[Mount]:
    """The file systems mounted on this device now."""
    if sys.platform.startswith("linux"):
        return _linux()
    if sys.platform == "win32":
        return _windows()
    return [Mount(Path("/"), "root:/", "/")]


def deepest(path: Path, mounts: Iterable[Mount]) -> Mount | None:
    """The mount ``path`` is on: the deepest that contains it."""
    text = str(path)
    best = None
    for mount in mounts:
        point = str(mount.path)
        inside = text == point or text.startswith(point if point.endswith(os.sep) else point + os.sep)
        # Equal: mounted over the other, later in the list; it is the one seen.
        if inside and (best is None or len(point) >= len(str(best.path))):
            best = mount
    return best


def under(path: Path, mounts: Iterable[Mount]) -> list[Mount]:
    """The mounts strictly inside ``path``: other volumes within an opened folder."""
    prefix = str(path).rstrip(os.sep) + os.sep
    return [m for m in mounts if str(m.path).startswith(prefix)]


@dataclass(frozen=True)
class Place:
    """A part of an opened folder on one volume: the folder itself, or a mount
    point inside it. ``prefix``: where ``path`` is from the volume's root
    (« bruno/Images/ », or « » at its root); ``away``: its disk is not here."""

    path: Path
    volume: str
    prefix: str
    away: bool = False

    def relative(self) -> Callable[[Path], str | None]:
        """A file's path on the volume, as the universe keeps it (made once)."""
        from .paths import relative_to
        inside, prefix = relative_to(self.path), self.prefix

        def relative(path: Path) -> str | None:
            found = inside(path)
            return None if found is None else prefix + found

        return relative

    def contains(self, path: Path) -> bool:
        text, own = str(path), str(self.path)
        return text == own or text.startswith(own.rstrip(os.sep) + os.sep)


def prefix_of(folder: Path, mount: Path) -> str:
    """« bruno/Images/ »: ``folder`` from ``mount``, as a volume keeps paths."""
    if folder == mount:
        return ""
    return folder.relative_to(mount).as_posix() + "/"


def settle(engine, root: Path, now: list[Mount]) -> tuple[Place, ...]:
    """The places of an opened folder, the deepest first, its own last. A disk
    recorded here deeper than what is mounted now is away: its volume still
    says which files are its own (« Brancher le disque … »)."""
    from photospaces.engine import mounts, volume_for
    recorded = mounts(engine)
    here = {m.path for m in now}

    def own() -> Place:
        mount = deepest(root, now)
        record = max((r for r in recorded if r[0] not in here and _inside(root, r[0])),
                     key=lambda r: len(str(r[0])), default=None)
        if record is not None and (mount is None or len(str(record[0])) > len(str(mount.path))):
            return Place(root, record[1], prefix_of(root, record[0]), away=True)
        if mount is None:  # No mount listed: the folder is its own volume, as at first.
            return Place(root, volume_for(engine, root), "")
        return Place(root, volume_for(engine, mount.path, mount.identity, mount.name),
                     prefix_of(root, mount.path))

    inner = [Place(m.path, volume_for(engine, m.path, m.identity, m.name), "") for m in under(root, now)]
    inner += [Place(path, volume, "", away=True) for path, volume, _ in recorded
              if path not in here and path != root and _inside(path, root)]
    inner.sort(key=lambda p: len(str(p.path)), reverse=True)
    return (*inner, own())


def _inside(path: Path, folder: Path) -> bool:
    text, own = str(path), str(folder)
    return text == own or text.startswith(own.rstrip(os.sep) + os.sep)


__all__ = ["Mount", "NETWORK", "Place", "deepest", "parse_mountinfo", "prefix_of", "settle",
           "system_mounts", "under"]
