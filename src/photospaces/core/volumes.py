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
from urllib.parse import unquote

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


# GNOME's GVFS shows every device it reaches through one FUSE mount (a phone by
# MTP, a share opened in Files, an online account): each folder in it is one
# device, named by what it is (« mtp:host=SAMSUNG_Galaxy_S21_R58N », « smb-share:
# server=nas,share=photos »). Each is its own volume, known by that name.
GVFS = "fuse.gvfsd-fuse"


def _gvfs_fields(name: str) -> tuple[str, dict[str, str]]:
    """« smb-share:server=nas,share=photos » → (« smb-share », {server, share})."""
    scheme, _, rest = name.partition(":")
    fields = {}
    for part in rest.split(","):
        key, _, value = part.partition("=")
        if key:
            fields[key] = unquote(value)
    return scheme, fields


# What GVFS reaches through the network: known by the address, as a share
# mounted by the system is (« smb-share » the same volume as cifs « //nas/photos »).
GVFS_NETWORK = {"smb-share", "sftp", "ftp", "dav", "davs", "nfs", "afp-volume"}


@dataclass(frozen=True)
class UsbDevice:
    """What a USB device says of itself (Linux: /sys/bus/usb/devices)."""

    vendor: str
    product_id: str
    serial: str
    product: str


USB_DEVICES = Path("/sys/bus/usb/devices")


def usb_device(port: str, folder: Path = USB_DEVICES) -> UsbDevice | None:
    """The device on a gphoto2 port (« [usb:001,007] »: bus 1, device 7), as the
    system lists it; None if not found (another system, unplugged meanwhile)."""
    found = re.fullmatch(r"\[usb:(\d+),(\d+)\]", port)
    if found is None:
        return None
    bus, number = int(found[1]), int(found[2])

    def read(entry: Path, name: str) -> str:
        try:
            return (entry / name).read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return ""

    try:
        entries = list(folder.iterdir())
    except OSError:
        return None
    for entry in entries:
        if read(entry, "busnum") == str(bus) and read(entry, "devnum") == str(number):
            return UsbDevice(read(entry, "idVendor"), read(entry, "idProduct"), read(entry, "serial"),
                             read(entry, "product"))
    return None


def usb_named(serial: str, folder: Path = USB_DEVICES) -> str:
    """What the USB device with this serial calls itself (an iPhone: « iPhone »);
    "" if none is plugged in. An iPhone's UDID is its USB serial, without its dash."""
    wanted = serial.replace("-", "").lower()
    try:
        entries = list(folder.iterdir())
    except OSError:
        return ""
    for entry in entries:
        try:
            if (entry / "serial").read_text(errors="replace").strip().replace("-", "").lower() == wanted:
                return (entry / "product").read_text(errors="replace").strip()
        except OSError:
            continue
    return ""


def gvfs_device(point: Path, name: str, usb: Path = USB_DEVICES) -> Mount:
    """One device seen through GVFS (``point``: its folder in the GVFS mount)."""
    scheme, fields = _gvfs_fields(name)
    if scheme in GVFS_NETWORK:
        server = fields.get("server") or fields.get("host", "")
        share = fields.get("share") or fields.get("volume", "")
        if scheme == "smb-share":
            identity = f"net://{server}/{share}"
        else:
            user = fields.get("user")
            identity = f"net:{scheme}://{user + '@' if user else ''}{server}"
        return Mount(point, identity, share or server)
    # A phone, a camera, an account: its name says which. A phone by MTP: its maker,
    # model and serial, the same at each plug. A camera by PTP (gphoto2): only its USB
    # port, which changes at each plug: the device on that port says its serial.
    if scheme == "google-drive":
        return Mount(point, f"gvfs:{name}", f"Google Drive ({fields.get('user', '')})".replace(" ()", ""))
    if scheme == "afc":  # An iPhone or an iPad (Apple's own protocol): known by its UDID.
        # « port=3 »: its apps' documents, another tree than its photos: another volume.
        port = f":{fields['port']}" if fields.get("port") else ""
        return Mount(point, f"gvfs:afc:{fields.get('host', name)}{port}",
                     usb_named(fields.get("host", ""), usb) or "iPhone")
    if scheme == "gphoto2":
        device = usb_device(fields.get("host", ""), usb)
        if device is not None and device.serial:
            return Mount(point, f"usb:{device.vendor}:{device.product_id}:{device.serial}",
                         device.product or "Appareil photo")
        return Mount(point, f"gvfs:{name}", (device.product if device else "") or "Appareil photo")
    host = fields.get("host") or fields.get("user") or name
    words = [w for w in host.replace("_", " ").split() if not _serial(w)]
    label = " ".join(w for i, w in enumerate(words) if i == 0 or w.lower() != words[i - 1].lower())
    return Mount(point, f"gvfs:{name}", label or host)


def _serial(word: str) -> bool:
    """A phone's serial at the end of its MTP name (« R58N12AB3CD »): not part of its name."""
    return len(word) >= 8 and any(c.isdigit() for c in word) and word.isalnum() and word.upper() == word


def gvfs_devices(mount: Mount, listdir=os.listdir, usb: Path = USB_DEVICES) -> list[Mount]:
    """The devices inside a GVFS mount, one volume each; none if it can't be listed."""
    try:
        names = listdir(mount.path)
    except OSError:
        return []
    return [gvfs_device(mount.path / name, name, usb) for name in sorted(names)]


def _linux() -> list[Mount]:
    try:
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return [Mount(Path("/"), "root:/", "/")]
    found = parse_mountinfo(lines, _by("/dev/disk/by-uuid"), _by("/dev/disk/by-label"))
    return found + [d for m in found if m.identity.startswith(GVFS + ":") for d in gvfs_devices(m)]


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


BLOCK_DEVICES = Path("/sys/dev/block")


def _device(path: Path) -> str:
    """The disk itself, whatever its partition (Linux); empty: not known (btrfs, a share)."""
    try:
        number = os.stat(path).st_dev
        entry = (BLOCK_DEVICES / f"{os.major(number)}:{os.minor(number)}").resolve(strict=True)
        return str(entry.parent if (entry / "partition").exists() else entry)
    except (OSError, AttributeError):
        return ""


def removable(path: Path) -> bool:
    """On a USB stick, a card: what the system says comes and goes. Not a USB hard disk, nor
    where the system says nothing."""
    try:
        return (Path(_device(path) or os.devnull) / "removable").read_text().strip() == "1"
    except OSError:
        return False


def same_disk(one: Path, other: Path, mounts: list[Mount]) -> bool:
    """One would break down with the other, as far as the system says."""
    a, b = deepest(one, mounts), deepest(other, mounts)
    if a is not None and b is not None and _file_system(a) == _file_system(b):
        return True
    return bool(_device(one)) and _device(one) == _device(other)


def _file_system(mount: Mount) -> str:
    """Without the part of it that is mounted (a btrfs subvolume)."""
    return mount.identity.split("/")[0] if mount.identity.startswith("uuid:") else mount.identity


def under(path: Path, mounts: Iterable[Mount]) -> list[Mount]:
    """The mounts strictly inside ``path``: other volumes within an opened folder."""
    prefix = str(path).rstrip(os.sep) + os.sep
    return [m for m in mounts if str(m.path).startswith(prefix)]


@dataclass(frozen=True)
class Place:
    """A part of an opened folder on one volume: the folder itself, or a mount
    point inside it. ``prefix``: where ``path`` is from the volume's root
    (« lucie/Images/ », or « » at its root); ``away``: its disk is not here."""

    path: Path
    volume: str
    prefix: str
    away: bool = False
    disk: str = ""  # What its disk is called (its label, a phone's model), to ask for it.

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
    """« lucie/Images/ »: ``folder`` from ``mount``, as a volume keeps paths."""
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
            return Place(root, record[1], prefix_of(root, record[0]), away=True, disk=named(record[1]))
        if mount is None:  # No mount listed: the folder is its own volume, as at first.
            return Place(root, volume_for(engine, root), "", disk=root.name)
        return Place(root, volume_for(engine, mount.path, mount.identity, mount.name),
                     prefix_of(root, mount.path), disk=mount.name)

    def named(volume: str) -> str:
        obj = engine.get(volume)
        return obj.attributes.get("name", "") if obj is not None else ""

    inner = [Place(m.path, volume_for(engine, m.path, m.identity, m.name), "", disk=m.name)
             for m in under(root, now)]
    inner += [Place(path, volume, "", away=True, disk=named(volume)) for path, volume, _ in recorded
              if path not in here and path != root and _inside(path, root)]
    inner.sort(key=lambda p: len(str(p.path)), reverse=True)
    return (*inner, own())


def _inside(path: Path, folder: Path) -> bool:
    text, own = str(path), str(folder)
    return text == own or text.startswith(own.rstrip(os.sep) + os.sep)


__all__ = ["GVFS", "GVFS_NETWORK", "USB_DEVICES", "Mount", "UsbDevice", "usb_device", "usb_named", "NETWORK", "Place", "gvfs_device", "gvfs_devices", "deepest", "parse_mountinfo", "prefix_of", "settle",
           "removable", "system_mounts", "under"]
