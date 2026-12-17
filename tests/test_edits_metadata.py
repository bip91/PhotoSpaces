"""Edit recipes and file information: the originals are only ever read."""

import json
from datetime import datetime
from PIL.TiffImagePlugin import IFDRational as Fraction

from PIL import Image

from photospaces.core import EditStore, Library, Recipe, Resize
from photospaces.core.edits import render
from photospaces.core.metadata import read_info

from conftest import make_photo, snapshot_tree


# -- recipes -------------------------------------------------------------------


def test_resize_keeps_proportions_and_never_enlarges():
    op = Resize(1024)
    assert op.output_size((4000, 3000)) == (1024, 768)
    assert op.output_size((3000, 4000)) == (768, 1024)
    assert op.output_size((800, 600)) == (800, 600)


def test_one_operation_of_each_kind():
    recipe = Recipe().with_operation(Resize(2048)).with_operation(Resize(640))
    assert recipe.operations == (Resize(640),)
    assert not recipe.without("resize")


def test_recipe_round_trip():
    recipe = Recipe((Resize(1600),))
    assert Recipe.from_list(recipe.to_list()) == recipe
    assert Recipe.from_list([{"op": "unknown"}, *recipe.to_list()]) == recipe


def test_apply_works_in_original_pixels_on_a_preview():
    preview = Image.new("RGB", (400, 300))  # A 4000 × 3000 photo, reduced.
    image, size = Recipe((Resize(1024),)).apply(preview, (4000, 3000))
    assert size == (1024, 768)
    assert image.size == (102, 77)  # Reduced in the same proportion.
    big_preview = Image.new("RGB", (2400, 1800))
    image, size = Recipe((Resize(1024),)).apply(big_preview, (4000, 3000))
    assert image.size == (1024, 768)  # Its real pixels.


def test_render_applies_the_recipe_upright(tmp_path):
    photo = make_photo(tmp_path / "p.jpg", size=(400, 200), orientation=6)  # Turned a quarter.
    image, size = render(photo, 2400, Recipe())
    assert size == image.size == (200, 400)
    image, size = render(photo, 2400, Recipe((Resize(100),)))
    assert size == image.size == (50, 100)


# -- the store -------------------------------------------------------------------


def test_store_persists_and_returns_the_previous_recipes(tmp_path):
    store = EditStore(tmp_path / "data")
    a, b = tmp_path / "a.jpg", tmp_path / "b.jpg"
    previous = store.put({a: Recipe((Resize(640),)), b: Recipe()})
    assert previous == {a: Recipe(), b: Recipe()}
    assert a in store and b not in store
    again = EditStore(tmp_path / "data")
    assert again.get(a) == Recipe((Resize(640),))
    store.put(previous)  # Undo.
    assert EditStore(tmp_path / "data").get(a) == Recipe()


def test_damaged_file_is_read_from_its_backup(tmp_path):
    data = tmp_path / "data"
    store = EditStore(data)
    a = tmp_path / "a.jpg"
    store.put({a: Recipe((Resize(640),))})
    store.put({a: Recipe((Resize(1024),))})
    (data / "edits.json").write_text("{broken", encoding="utf-8")
    assert EditStore(data).get(a) == Recipe((Resize(640),))
    assert json.loads((data / "edits.json.bak").read_text())["version"] == 1


def test_editing_writes_nothing_in_the_photo_folders(photos, tmp_path):
    before = snapshot_tree(photos)
    lib = Library(edits=EditStore(tmp_path / "data"))
    lib.open_folder(photos)
    paths = [e.path for e in lib.elements()]
    lib.edits.put({p: Recipe((Resize(16),)) for p in paths})
    for path in paths:
        render(path, 2400, lib.edits.get(path))
        read_info(path)
    assert snapshot_tree(photos) == before
    assert (tmp_path / "data" / "edits.json").exists()


def test_edit_survives_trash_and_restore(photos):
    lib = Library()
    lib.open_folder(photos)
    path = photos.resolve() / "Noël" / "Sapin.jpg"
    lib.edits.put({path: Recipe((Resize(16),))})
    lib.restore(lib.trash([path]).entries)
    assert lib.edits.get(path) == Recipe((Resize(16),))


# -- file information ------------------------------------------------------------


def test_read_info_of_a_photo(tmp_path):
    path = tmp_path / "p.jpg"
    exif = Image.Exif()
    exif[0x010F] = "Canon"
    exif[0x0110] = "Canon EOS 80D"
    sub = exif.get_ifd(0x8769)
    sub[0x9003] = "2024:07:14 10:30:00"
    sub[0x829A] = Fraction(1, 250)
    sub[0x829D] = Fraction(28, 10)
    sub[0x8827] = 200
    sub[0x920A] = Fraction(50, 1)
    sub[0x9209] = 1
    gps = exif.get_ifd(0x8825)
    gps[1], gps[2] = "N", (Fraction(48), Fraction(38), Fraction(0))
    gps[3], gps[4] = "W", (Fraction(2), Fraction(1), Fraction(30))
    Image.new("RGB", (64, 48)).save(path, "JPEG", exif=exif)

    info = read_info(path)
    assert (info.format, info.width, info.height) == ("JPEG", 64, 48)
    assert info.taken == datetime(2024, 7, 14, 10, 30)
    assert info.camera == "Canon EOS 80D"
    assert info.exposure == 1 / 250 and info.f_number == 2.8
    assert info.iso == 200 and info.focal_length == 50 and info.flash is True
    assert round(info.latitude, 4) == 48.6333
    assert round(info.longitude, 4) == -2.025


def test_read_info_of_a_non_image(photos):
    info = read_info(photos / "Noël" / "menu.pdf")
    assert info.format is None and info.width is None
    assert info.size_bytes > 0
