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
