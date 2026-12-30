"""Access points (core/access) and the mounts not tested before: a phone or a
share through GNOME's GVFS, a camera known by its serial, a disk unplugged
while it is read, a disk inside a folder away with the cache emptied."""

import shutil
from datetime import datetime
from pathlib import Path

from conftest import make_photo
from photospaces.core import Library
from photospaces.core.access import FolderAccess
from photospaces.core.volumes import GVFS, Mount, gvfs_device, gvfs_devices, parse_mountinfo, usb_device
from photospaces.core.photolibrary import open_universe


class Disks:
    """The mounts a test says are there: (path, identity[, name])."""

    def __init__(self, *mounts):
        self.now = [Mount(Path(m[0]), m[1], m[2] if len(m) > 2 else Path(m[0]).name) for m in mounts]

    def __call__(self):
        return list(self.now)


def _library(tmp_path, disks, cache="cache"):
    return Library(engine=open_universe(tmp_path / "data", tmp_path / cache), mounts=disks)


# -- what GVFS shows: one device per folder of its mount ----------------------------

def test_a_phone_is_known_by_its_maker_model_and_serial_named_without_the_serial():
    phone = gvfs_device(Path("/g/a"), "mtp:host=SAMSUNG_SAMSUNG_Android_R58N12AB3CD")
    assert phone.identity == "gvfs:mtp:host=SAMSUNG_SAMSUNG_Android_R58N12AB3CD"
    assert phone.name == "SAMSUNG Android"
    assert gvfs_device(Path("/g/b"), "mtp:host=Google_Pixel_7_2A111FDH2000XY").name == "Google Pixel 7"
    assert gvfs_device(Path("/g/c"), "google-drive:host=gmail.com,user=marie").name == "Google Drive (marie)"


def test_a_share_through_gvfs_is_the_same_volume_as_mounted_by_the_system():
    share = gvfs_device(Path("/g/s"), "smb-share:server=nas.local,share=photos%20famille")
    (cifs,) = parse_mountinfo(
        ["36 25 0:50 / /mnt/nas rw - cifs //nas.local/photos\\040famille rw"], {}, {})
    assert share.identity == cifs.identity == "net://nas.local/photos famille"
    assert share.name == "photos famille"


def test_a_camera_is_known_by_the_serial_its_usb_port_says(tmp_path):
    usb = tmp_path / "usb"
    for entry, bus, number, serial, product in (("1-1", 1, 3, "", "Hub"),
                                                ("1-2", 1, 7, "0123456789", "Canon EOS 250D")):
        (usb / entry).mkdir(parents=True)
        for name, value in (("busnum", bus), ("devnum", number), ("serial", serial), ("product", product),
                            ("idVendor", "04a9"), ("idProduct", "32e1")):
            (usb / entry / name).write_text(f"{value}\n")
    assert usb_device("[usb:001,007]", usb).serial == "0123456789"
    camera = gvfs_device(Path("/g/cam"), "gphoto2:host=%5Busb%3A001%2C007%5D", usb)
    assert camera.identity == "usb:04a9:32e1:0123456789" and camera.name == "Canon EOS 250D"
    moved = gvfs_device(Path("/g/cam"), "gphoto2:host=%5Busb%3A001%2C009%5D", usb)  # Plugged elsewhere…
    (usb / "1-2" / "devnum").write_text("9\n")
    again = gvfs_device(Path("/g/cam"), "gphoto2:host=%5Busb%3A001%2C009%5D", usb)
    assert again.identity == camera.identity  # …the same camera, the same volume.
    assert moved.name == "Appareil photo"  # Nothing on that port (yet): named plainly, never wrongly.
    hub = gvfs_device(Path("/g/hub"), "gphoto2:host=%5Busb%3A001%2C003%5D", usb)
    assert hub.identity.startswith("gvfs:")  # No serial: known by its port only.


def test_an_iphone_is_known_by_its_udid_and_named_as_it_names_itself(tmp_path):
    usb = tmp_path / "usb"
    (usb / "1-3").mkdir(parents=True)
    (usb / "1-3" / "serial").write_text("00008030001A2B3C4D5E6F70\n")
    (usb / "1-3" / "product").write_text("iPhone\n")
    iphone = gvfs_device(Path("/g/i"), "afc:host=00008030-001A2B3C4D5E6F70", usb)
    assert iphone.identity == "gvfs:afc:00008030-001A2B3C4D5E6F70" and iphone.name == "iPhone"
    apps = gvfs_device(Path("/g/i3"), "afc:host=00008030-001A2B3C4D5E6F70,port=3", usb)
    assert apps.identity == iphone.identity + ":3" and apps.name == "iPhone"  # Its apps' documents.
    assert gvfs_device(Path("/g/i"), "afc:host=00008030-001A2B3C4D5E6F70", tmp_path / "none").name == "iPhone"


def test_the_devices_inside_gvfs_are_listed_one_volume_each():
    gvfs = Mount(Path("/run/user/1000/gvfs"), f"{GVFS}:gvfsd-fuse@/run/user/1000/gvfs", "gvfs")
    found = gvfs_devices(gvfs, lambda _: ["smb-share:server=nas,share=p", "mtp:host=Google_Pixel_7_X1Y2Z3W4"])
    assert [m.name for m in found] == ["Google Pixel 7", "p"]
    assert gvfs_devices(gvfs, lambda _: (_ for _ in ()).throw(OSError())) == []


def test_a_phone_through_gvfs_unplugged_keeps_its_photos_and_is_asked_by_its_name(tmp_path):
    gvfs = tmp_path / "gvfs"
    phone = gvfs / "mtp:host=Google_Pixel_7_2A111FDH2000XY"
    dcim = phone / "Internal shared storage" / "DCIM"
    make_photo(dcim / "IMG_1.jpg", datetime(2026, 5, 1))
    disks = Disks((tmp_path, "uuid:HOME"), (gvfs, f"{GVFS}:gvfsd-fuse@{gvfs}", "gvfs"),
                  (phone, "gvfs:mtp:host=Google_Pixel_7_2A111FDH2000XY", "Google Pixel 7"))
    library = _library(tmp_path, disks)
    library.open_folder(dcim)
    root = dcim.resolve()
    photo = library.get(dcim / "IMG_1.jpg")
    assert library.engine.get(library.volume_of(root)).attributes["name"] == "Google Pixel 7"

    shutil.move(phone, tmp_path / "away")  # Unplugged: its folder leaves the GVFS mount.
    disks.now = disks.now[:2]
    library.look_for_disks()
    assert root in library.unplugged
    again = _library(tmp_path, disks, cache="emptied")  # Restarted, the cache emptied.
    again.add_folder(dcim)
    kept = again.get(dcim / "IMG_1.jpg")
    assert kept.id == photo.id and kept.taken_at == datetime(2026, 5, 1)
    assert again.disk_name(kept) == "Google Pixel 7"  # « Branchez Google Pixel 7 », not « DCIM ».


# -- the file system: unplugged while read, a disk inside away -----------------------

def test_a_disk_unplugged_while_it_is_read_is_away_and_nothing_is_forgotten(tmp_path):
    usb = tmp_path / "usb"
    make_photo(usb / "a.jpg", datetime(2026, 1, 1))
    disks = Disks((tmp_path, "uuid:HOME"), (usb, "uuid:USB"))
    library = _library(tmp_path, disks)
    library.open_folder(usb)
    root, a = usb.resolve(), library.get(usb / "a.jpg").id
    files = list(library.accesses[root].files())  # Listed in a worker…
    shutil.move(usb, tmp_path / "away")  # …then unplugged before the result is taken.
    disks.now = disks.now[:1]
    result = library.refresh(root, files=files)
    assert result.unplugged and root in library.unplugged
    assert library.get(usb / "a.jpg").id == a


def test_a_disk_inside_a_folder_away_its_cache_emptied_still_shows_its_photos(tmp_path):
    images = tmp_path / "disk" / "Images"
    make_photo(images / "a.jpg", datetime(2026, 1, 1))
    make_photo(images / "NAS" / "n.jpg", datetime(2026, 1, 2))
    disks = Disks((tmp_path / "disk", "uuid:HOME"), (images / "NAS", "net://nas/photos", "NAS famille"))
    library = _library(tmp_path, disks)
    library.open_folder(images)
    n = library.get(images / "NAS" / "n.jpg")
    shutil.move(images / "NAS", tmp_path / "nas-away")
    (images / "NAS").mkdir()  # The share unmounted: an empty folder stays.
    disks.now = disks.now[:1]
    again = _library(tmp_path, disks, cache="emptied")
    again.add_folder(images)
    kept = again.get(images / "NAS" / "n.jpg")
    assert kept.id == n.id and kept.taken_at == datetime(2026, 1, 2)
    assert again.is_unplugged(kept) and not again.is_unplugged(again.get(images / "a.jpg"))
    assert again.disk_name(kept) == "NAS famille"


def test_a_folder_missing_from_a_disk_here_is_asked_by_its_own_name(tmp_path):
    folder = tmp_path / "Vacances"
    make_photo(folder / "a.jpg", datetime(2026, 1, 1))
    disks = Disks((tmp_path, "uuid:HOME", "Disque principal"))
    library = _library(tmp_path, disks)
    library.open_folder(folder)
    shutil.move(folder, tmp_path / "ailleurs")
    library.look_for_disks()
    assert library.disk_name(library.get(folder / "a.jpg")) == "Vacances"  # The disk is here.


def test_an_access_point_says_where_and_whether_its_files_are(tmp_path):
    make_photo(tmp_path / "f" / "a.jpg", datetime(2026, 1, 1))
    library = _library(tmp_path, Disks((tmp_path, "uuid:HOME")))
    library.open_folder(tmp_path / "f")
    access = library.accesses[(tmp_path / "f").resolve()]
    assert isinstance(access, FolderAccess)
    assert [p.name for p, _ in access.files()] == ["a.jpg"]
    assert not access.away and not access.is_away(tmp_path / "f" / "a.jpg")
    assert access.reachable(holds_files=True) and not access.gone()
