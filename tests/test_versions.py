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


def test_a_version_is_known_by_what_its_file_says_ours_and_lightzones(tmp_path):
    """Read with the header (one opening): our « _ps » by its XMP, LightZone's
    « _lzn » by the segment it keeps (relativePath); each found beside its
    original; a photo naming itself, or an original not here, is no version."""
    from photospaces.core.exif import read_header
    from photospaces.core.library import Library
    root = tmp_path / "p"
    original = make_photo(root / "IMG_1.jpg", datetime(2024, 7, 14, 10, 30))
    ours = save_version(original, Recipe((Orient(1, False),)))
    lzn = make_photo(root / "IMG_1_lzn.jpg")
    with Image.open(lzn) as image:  # As LightZone writes it: its transform in an APP4 segment.
        data = image.tobytes(), image.size
    picture = Image.frombytes("RGB", data[1], data[0])
    picture.save(lzn, "JPEG", extra=b"")
    raw = lzn.read_bytes()
    transform = (b'<LightZoneTransform xmlns="http://www.lightcrafts.com/lightzone/LightZoneTransform" version="8">'
                 b'<Image orientation="1" path="/ailleurs/IMG_1.jpg" relativePath="IMG_1.jpg"/></LightZoneTransform>')
    segment = b"\xff\xe4" + (len(transform) + 2).to_bytes(2, "big") + transform
    lzn.write_bytes(raw[:2] + segment + raw[2:])
    lonely = save_version(make_photo(tmp_path / "q" / "Z.jpg"), Recipe((Orient(1, False),)))
    (tmp_path / "q" / "Z.jpg").unlink()
    assert read_header(ours).derived_from == "IMG_1.jpg"
    assert read_header(lzn).derived_from == "IMG_1.jpg"
    assert read_header(original).derived_from is None
    lib = Library()
    lib.open_folder(root)
    lib.open_folder(tmp_path / "q")
    lib.apply_dates([(p, h.taken_at, h.size, h.camera, h.derived_from)
                     for p in (ours, lzn, original, lonely) for h in [read_header(p)]])
    first = lib.get(original.resolve())
    assert [e.name for e in lib.versions_of(first)] == ["IMG_1_lzn.jpg", "IMG_1_ps.jpg"]
    assert lib.original_of(lib.get(lzn.resolve())) is first
    assert lib.original_of(first) is None and lib.original_of(lib.get(lonely.resolve())) is None
