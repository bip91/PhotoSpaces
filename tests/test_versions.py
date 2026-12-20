"""« Enregistrer comme version » (core/versions.py): beside the original, never over a file."""

from datetime import datetime

from PIL import Image

from conftest import make_photo, snapshot_tree
from photospaces.core import sidecar
from photospaces.core.edits import Crop, Orient, Recipe
from photospaces.core.exif import read_header
from photospaces.core.versions import derived_from, save_version, version_path


def test_a_version_beside_its_original_never_over_a_file(tmp_path):
    original = make_photo(tmp_path / "IMG_1.jpg", datetime(2024, 7, 14, 10, 30), size=(400, 300))
    before = snapshot_tree(tmp_path)
    recipe = Recipe((Orient(1, False), Crop(0, 0, 1, 0.5)))
    first = save_version(original, recipe)
    assert first.name == "IMG_1_ps.jpg"
    with Image.open(first) as image:
        assert image.size == (300, 200)  # Turned (300 × 400), the top half kept.
        xmp = image.info["xmp"]
    assert sidecar.parse(xmp)["recipe"] == recipe.to_list()
    assert derived_from(first) == "IMG_1.jpg"
    header = read_header(first)
    assert header.taken_at == datetime(2024, 7, 14, 10, 30) and header.size == (300, 200)  # Dated, upright.
    second = save_version(original, recipe)
    assert second.name == "IMG_1_ps2.jpg" and version_path(original).name == "IMG_1_ps3.jpg"
    after = snapshot_tree(tmp_path)
    assert {k: v for k, v in after.items() if "_ps" not in k} == before  # The original only read.
    assert sorted(p.name for p in tmp_path.iterdir()) == ["IMG_1.jpg", "IMG_1_ps.jpg", "IMG_1_ps2.jpg"]


def test_a_version_elsewhere_and_a_photo_saying_nothing(tmp_path):
    original = make_photo(tmp_path / "photos" / "A.jpg")
    out = tmp_path / "Sorties"
    out.mkdir()
    made = save_version(original, Recipe((Orient(2, False),)), out)
    assert made == out / "A_ps.jpg"
    assert derived_from(original) is None


def test_a_version_of_a_photo_turned_by_its_exif_is_upright_and_says_so(tmp_path):
    original = make_photo(tmp_path / "B.jpg", size=(400, 300), orientation=6)  # Shown 300 × 400.
    made = save_version(original, Recipe((Crop(0, 0, 1, 0.5),)))
    with Image.open(made) as image:
        assert image.size == (300, 200) and image.getexif().get(0x0112) == 1
    assert read_header(made).size == (300, 200)
