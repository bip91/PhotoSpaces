"""Volumes away: an opened folder whose disk is unplugged keeps its photos."""

import shutil

from photospaces.core.index import Index
from photospaces.core.library import Library
from photospaces.core.photolibrary import open_universe
from photospaces.engine import known_files


def _open(tmp_path, folder):
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    library = Library(index=Index(tmp_path / "index.sqlite"), engine=engine)
    root = library.add_folder(folder)
    return library, root


def test_an_unplugged_folder_keeps_its_photos_known_and_shown(tmp_path, photos):
    library, root = _open(tmp_path, photos)
    library.refresh(root, read_dates=True)
    while library.register_identities(root):
        pass
    count, ids = len(library), {e.path: e.id for e in library.elements()}
    volume = library.volume_of(root)

    shutil.move(photos, tmp_path / "away")  # The disk unplugged.
    library, root = _open(tmp_path, photos)
    assert root in library.unplugged and len(library) == count
    result = library.refresh(root)
    assert result.unplugged and len(library) == count  # Nothing forgotten, nothing emptied.
    assert {e.path: e.id for e in library.elements()} == ids
    assert len(known_files(library.engine, volume)) == count
    assert all(library.is_unplugged(e) for e in library.elements())

    photos.mkdir()  # A mount point without its disk: an empty folder.
    assert library.refresh(root).unplugged and len(library) == count
    photos.rmdir()

    shutil.move(tmp_path / "away", photos)  # Plugged back.
    result = library.refresh(root)
    assert not result.unplugged and root not in library.unplugged
    assert {e.path: e.id for e in library.elements()} == ids
    assert not any(library.is_unplugged(e) for e in library.elements())


def test_a_new_empty_folder_is_simply_empty(tmp_path):
    folder = tmp_path / "Vide"
    folder.mkdir()
    library, root = _open(tmp_path, folder)
    assert root not in library.unplugged and not library.refresh(root).unplugged


def test_an_unplugged_photo_keeps_its_thumbnails_plain_and_edited(tmp_path, photos):
    from photospaces.core.edits import Orient, Recipe
    from photospaces.core.thumbnails import ThumbnailCache
    library, root = _open(tmp_path, photos)
    library.refresh(root, read_dates=True)
    cache = ThumbnailCache(tmp_path / "thumbs")
    path = photos / "Noël" / "Sapin.jpg"
    recipe = Recipe((Orient(1, False),))
    plain, edited = cache.get(path), cache.get(path, recipe)
    assert plain and edited and library.stamp(path) is None

    shutil.move(photos, tmp_path / "away")
    library.refresh(root)
    stamp = library.stamp(path)
    assert stamp is not None and (stamp.width, stamp.height) == (64, 48)
    assert cache.get(path) is None  # Without what the index knows: nothing to go by.
    assert cache.get(path, stamp=stamp) == plain
    assert cache.get(path, recipe, stamp) == edited


# -- a volume is its disk (core/volumes) --------------------------------------------

from datetime import datetime  # noqa: E402
from pathlib import Path  # noqa: E402

from conftest import make_photo  # noqa: E402
from photospaces.core.volumes import Mount, parse_mountinfo  # noqa: E402
from photospaces.engine import mounts, register, volume_for  # noqa: E402


class Disks:
    """The mounts a test says are there: (path, identity)."""

    def __init__(self, *mounts):
        self.now = [Mount(Path(p), identity, Path(p).name) for p, identity in mounts]

    def __call__(self):
        return list(self.now)


def _library(tmp_path, disks):
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    return Library(engine=engine, mounts=disks)


def _ids(library):
    return {e.path: e.id for e in library.elements()}


def test_mountinfo_says_what_each_file_system_is():
    lines = [
        "44 1 8:6 / / rw - ext4 /dev/sda6 rw",
        "60 44 8:7 / /home rw - ext4 /dev/sda7 rw",
        "70 60 0:50 / /home/b/Images/NAS rw - cifs //nas/photos rw",
        "80 44 0:51 / /media/b/Mon\\040disque rw - vfat /dev/sdb1 rw",
        "90 44 0:31 /@data /data rw - btrfs /dev/sda8 rw",
        "34 44 0:29 / /run rw - tmpfs tmpfs rw",
    ]
    uuids = {"/dev/sda6": "R", "/dev/sda7": "H", "/dev/sdb1": "B642-FEE2", "/dev/sda8": "D"}
    found = {str(m.path): (m.identity, m.name) for m in
             parse_mountinfo(lines, uuids, {"/dev/sdb1": "VACANCES"}, real=lambda p: p)}
    assert found == {
        "/": ("uuid:R", "/"), "/home": ("uuid:H", "home"),
        "/home/b/Images/NAS": ("net://nas/photos", "NAS"),
        "/media/b/Mon disque": ("uuid:B642-FEE2", "VACANCES"),
        "/data": ("uuid:D/@data", "data"),  # A part of a file system: another tree.
        "/run": ("tmpfs:tmpfs@/run", "run"),
    }


def test_a_folder_then_its_parent_keep_their_identities(tmp_path):
    disk = tmp_path / "disk"
    make_photo(disk / "Images" / "2026" / "a.jpg", datetime(2026, 1, 1))
    make_photo(disk / "Images" / "b.jpg", datetime(2026, 1, 2))
    disks = Disks((disk, "uuid:HOME"))
    library = _library(tmp_path, disks)
    library.open_folder(disk / "Images" / "2026")
    a = library.get(disk / "Images" / "2026" / "a.jpg").id
    library.close_folder((disk / "Images" / "2026").resolve())
    library.open_folder(disk / "Images")
    assert library.get(disk / "Images" / "2026" / "a.jpg").id == a
    assert library.files_known((disk / "Images").resolve()).keys() == {"2026/a.jpg", "b.jpg"}


def test_a_disk_mounted_elsewhere_is_the_same_volume(tmp_path):
    make_photo(tmp_path / "usb1" / "Photos" / "a.jpg", datetime(2026, 1, 1))
    disks = Disks((tmp_path / "usb1", "uuid:USB"))
    library = _library(tmp_path, disks)
    library.open_folder(tmp_path / "usb1" / "Photos")
    a = library.get(tmp_path / "usb1" / "Photos" / "a.jpg").id
    volume = library.volume_of((tmp_path / "usb1" / "Photos").resolve())
    library.close_folder((tmp_path / "usb1" / "Photos").resolve())
    shutil.move(tmp_path / "usb1", tmp_path / "usb2")  # Plugged in again: another mount point.
    disks.now = [Mount(tmp_path / "usb2", "uuid:USB", "usb2")]
    library.open_folder(tmp_path / "usb2" / "Photos")
    assert library.get(tmp_path / "usb2" / "Photos" / "a.jpg").id == a
    assert library.volume_of((tmp_path / "usb2" / "Photos").resolve()) == volume


def test_a_disk_mounted_inside_an_opened_folder_is_its_own_volume_and_kept_away(tmp_path):
    images = tmp_path / "disk" / "Images"
    make_photo(images / "a.jpg", datetime(2026, 1, 1))
    make_photo(images / "NAS" / "n.jpg", datetime(2026, 1, 2))
    disks = Disks((tmp_path / "disk", "uuid:HOME"), (images / "NAS", "net://nas/photos"))
    library = _library(tmp_path, disks)
    library.open_folder(images)
    root = images.resolve()
    n = library.get(images / "NAS" / "n.jpg")
    nas = volume_for(library.engine, images / "NAS", "net://nas/photos")
    assert known_files(library.engine, nas).keys() == {"n.jpg"}
    assert library.volume_of(root) != nas and "NAS/n.jpg" not in library.files_known(root)

    shutil.move(images / "NAS", tmp_path / "nas-away")  # The share unmounted: an empty folder.
    (images / "NAS").mkdir()
    disks.now = disks.now[:1]
    library.refresh(root)
    assert library.get(images / "NAS" / "n.jpg").id == n.id  # Kept, not forgotten.
    assert library.is_unplugged(library.get(images / "NAS" / "n.jpg"))
    assert not library.is_unplugged(library.get(images / "a.jpg")) and root not in library.unplugged
    assert known_files(library.engine, nas).keys() == {"n.jpg"}

    (images / "NAS").rmdir()
    shutil.move(tmp_path / "nas-away", images / "NAS")
    disks.now.append(Mount(images / "NAS", "net://nas/photos", "NAS"))
    library.refresh(root)
    assert not library.is_unplugged(library.get(images / "NAS" / "n.jpg"))


def test_an_opened_folder_on_a_disk_away_is_known_by_that_disk(tmp_path):
    make_photo(tmp_path / "usb" / "Photos" / "a.jpg", datetime(2026, 1, 1))
    disks = Disks((tmp_path, "uuid:HOME"), (tmp_path / "usb", "uuid:USB"))
    library = _library(tmp_path, disks)
    library.open_folder(tmp_path / "usb" / "Photos")
    root = (tmp_path / "usb" / "Photos").resolve()
    volume = library.volume_of(root)
    library.close_folder(root)
    shutil.move(tmp_path / "usb", tmp_path / "away")
    disks.now = disks.now[:1]
    assert library.add_folder(root) == root
    assert root in library.unplugged and library.volume_of(root) == volume


def test_the_first_volumes_go_onto_their_disk_once_with_their_work(tmp_path):
    """Opened folders were the volumes of the POC: their files are rebased onto
    their disk's volume; a file known twice keeps its first identity."""
    disk = tmp_path / "disk"
    make_photo(disk / "Images" / "2026" / "a.jpg", datetime(2026, 1, 1))
    make_photo(disk / "Images" / "b.jpg", datetime(2026, 1, 2))
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    images, year = (disk / "Images").resolve(), (disk / "Images" / "2026").resolve()
    first = register(engine, volume_for(engine, images), [("2026/a.jpg", "photo"), ("b.jpg", "photo")])
    twice = register(engine, volume_for(engine, year), [("a.jpg", "photo")])
    with engine.operation("Noter", "test"):
        engine.update(twice["a.jpg"], {"rating": 2}, expected_rev=1)
    library = Library(engine=engine, mounts=Disks((disk, "uuid:HOME")))
    library.open_folder(images)
    assert _ids(library) == {images / "2026" / "a.jpg": first["2026/a.jpg"], images / "b.jpg": first["b.jpg"]}
    assert [fs for _, _, fs in mounts(engine)] == ["uuid:HOME"]  # One volume, its disk.
    assert engine.get(twice["a.jpg"]).attributes == {"rating": 2}  # Its work kept, apart, and said.
    assert library.volume_notes and "connues deux fois" in library.volume_notes[0]


def test_a_disk_mounted_inside_an_opened_folder_is_noticed(tmp_path):
    images = tmp_path / "disk" / "Images"
    make_photo(images / "a.jpg", datetime(2026, 1, 1))
    (images / "NAS").mkdir()
    disks = Disks((tmp_path / "disk", "uuid:HOME"))
    library = _library(tmp_path, disks)
    library.open_folder(images)
    assert library.look_for_disks() == ([], [])
    disks.now.append(Mount(images / "NAS", "net://nas/photos", "NAS"))
    assert library.look_for_disks() == ([images.resolve()], [])


def test_read_again_a_photo_that_is_another_one_now_is_said(tmp_path):
    """The same name, another photo (a camera's counter started again): its
    header says another date; it is said, for the person to look."""
    from photospaces.core import exif
    folder = tmp_path / "Photos"
    make_photo(folder / "IMG_0001.jpg", datetime(2020, 5, 1, 10))
    make_photo(folder / "IMG_0002.jpg", datetime(2020, 5, 1, 11))
    library = Library()
    library.open_folder(folder)
    root = folder.resolve()
    make_photo(folder / "IMG_0001.jpg", datetime(2026, 2, 3, 9), color="blue")  # Another photo.
    assert library.reindex(root) == 2
    library.refresh(root)
    library.apply_dates([(p, (h := exif.read_header(p)).taken_at, h.size, h.camera, h.derived_from)
                         for p in library.pending_dates()])
    assert library.differing == [root / "IMG_0001.jpg"]
