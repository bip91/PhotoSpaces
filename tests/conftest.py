import hashlib
import os
import stat
import sys
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

EXIF_IFD = 0x8769
DATETIME_ORIGINAL = 0x9003


def make_photo(path: Path, taken_at: datetime | None = None, size=(64, 48), color="red",
               orientation: int | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", size, color)
    exif = Image.Exif()
    if taken_at is not None:
        exif.get_ifd(EXIF_IFD)[DATETIME_ORIGINAL] = taken_at.strftime("%Y:%m:%d %H:%M:%S")
    if orientation is not None:
        exif[0x0112] = orientation
    image.save(path, "JPEG", exif=exif)
    return path


def snapshot_tree(root: Path) -> dict[str, tuple]:
    """Every file and folder under root, hidden ones included: content and times."""
    state = {}
    for folder, dirs, files in os.walk(root):
        for name in dirs:
            p = Path(folder, name)
            state[p.relative_to(root).as_posix() + "/"] = ("dir", stat.S_IMODE(p.stat().st_mode))
        for name in files:
            p = Path(folder, name)
            st = p.stat()
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            state[p.relative_to(root).as_posix()] = (digest, st.st_mtime_ns, stat.S_IMODE(st.st_mode))
    return state


@pytest.fixture
def photos(tmp_path) -> Path:
    """A small library: dated photos, an undated one, a video, a document,
    a hidden file and a nested folder."""
    root = tmp_path / "Photos"
    make_photo(root / "2024 Bretagne" / "IMG_0001.jpg", datetime(2024, 7, 14, 10, 30), color="blue")
    make_photo(root / "2024 Bretagne" / "IMG_0002.jpg", datetime(2024, 7, 14, 11, 0), color="green")
    make_photo(root / "2024 Bretagne" / "IMG_0003.jpg", datetime(2024, 7, 15, 9, 0))
    make_photo(root / "Noël" / "Sapin.jpg", datetime(2023, 12, 25, 18, 0))
    make_photo(root / "Noël" / "sans-date.jpg")
    (root / "Noël" / "clip.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42 fake video")
    (root / "Noël" / "menu.pdf").write_bytes(b"%PDF-1.4 fake")
    (root / "Noël" / ".picasa.ini").write_text("[Picasa]\n")
    return root


@pytest.fixture
def read_only(request):
    """Make a tree read-only for the test, and writable again afterwards."""
    if sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0):
        pytest.skip("read-only permissions are not enforced here")
    touched = []

    def apply(root: Path) -> Path:
        for folder, dirs, files in os.walk(root, topdown=False):
            for name in files:
                os.chmod(Path(folder, name), 0o444)
            os.chmod(folder, 0o555)
            touched.append(Path(folder))
        return root

    yield apply
    for folder in touched:
        os.chmod(folder, 0o755)


def make_raw(path: Path, taken: datetime | None = None, size=(1500, 1000), orientation: int = 1,
             camera: str = "NIKON D3200", colour=(200, 40, 40)) -> Path:
    """A raw file (DNG) as a camera writes it: a thumbnail's directory first,
    then the raw data, then the large JPEG the camera made. ``size``: the JPEG's."""
    import io
    import struct

    from PIL import Image
    inside = io.BytesIO()
    Image.new("RGB", size, colour).save(inside, "JPEG")
    jpeg, raw_side = inside.getvalue(), 64
    make = camera.split()[0]
    pixels = struct.pack("<H", 500) * raw_side * raw_side
    blob, base = bytearray(), 8

    def put(data: bytes) -> int:
        at = base + len(blob)
        blob.extend(data + b"\0" * (len(data) % 2))
        return at

    def directory(entries) -> int:
        entries = sorted(entries)
        packed = b""
        for tag, kind, values in entries:
            if kind == 2:
                data, count = values.encode() + b"\0", len(values) + 1
            elif kind == 10:
                data, count = b"".join(struct.pack("<ii", round(v * 10000), 10000) for v in values), len(values)
            else:
                data = struct.pack("<" + {1: "B", 3: "H", 4: "I"}[kind] * len(values), *values)
                count = len(values)
            data = data.ljust(4, b"\0") if len(data) <= 4 else struct.pack("<I", put(data))
            packed += struct.pack("<HHI", tag, kind, count) + data
        return put(struct.pack("<H", len(entries)) + packed + struct.pack("<I", 0))

    raw = directory([(254, 4, [0]), (256, 4, [raw_side]), (257, 4, [raw_side]), (258, 3, [16]), (259, 3, [1]),
                     (262, 3, [32803]), (273, 4, [put(pixels)]), (277, 3, [1]), (278, 4, [raw_side]),
                     (279, 4, [len(pixels)]), (33421, 3, [2, 2]), (33422, 1, [0, 1, 1, 2]), (50717, 4, [4095])])
    large = directory([(254, 4, [1]), (256, 4, [size[0]]), (257, 4, [size[1]]), (258, 3, [8, 8, 8]), (259, 3, [7]),
                       (262, 3, [6]), (273, 4, [put(jpeg)]), (277, 3, [3]), (278, 4, [size[1]]), (279, 4, [len(jpeg)])])
    first = [(254, 4, [1]), (256, 4, [160]), (257, 4, [120]), (258, 3, [8, 8, 8]), (259, 3, [1]), (262, 3, [2]),
             (271, 2, make), (272, 2, camera), (273, 4, [put(bytes(160 * 120 * 3))]), (274, 3, [orientation]),
             (277, 3, [3]), (278, 4, [120]), (279, 4, [160 * 120 * 3]), (330, 4, [raw, large]),
             (50706, 1, [1, 4, 0, 0]), (50708, 2, camera), (50721, 10, [1, 0, 0, 0, 1, 0, 0, 0, 1])]
    if taken is not None:
        first.append((34665, 4, [directory([(36867, 2, taken.strftime("%Y:%m:%d %H:%M:%S"))])]))
    start = directory(first)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"II*\0" + struct.pack("<I", start) + blob)
    return path
