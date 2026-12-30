"""Raw files (core/raw): the picture the camera made, read as any photo's;
the raw file of a shot whose JPEG is beside it goes under it."""

from dataclasses import replace
from datetime import datetime

import pytest

from photospaces.core import Library, ThumbnailCache
from photospaces.core.exif import read_header
from photospaces.core.imaging import load_preview, opened
from photospaces.core.metadata import read_info
from photospaces.presentation.originals import RAW, RAW_BESIDE, RAW_UNDER, Originals

from conftest import make_photo, make_raw, snapshot_tree

DAY = datetime(2015, 3, 1, 10)


def test_a_raw_file_shows_the_picture_its_camera_made(tmp_path):
    path = make_raw(tmp_path / "p" / "DSC_1.NEF", DAY)
    before = snapshot_tree(tmp_path / "p")
    header = read_header(path)
    assert (header.size, header.taken_at, header.camera) == ((1500, 1000), DAY, "NIKON D3200")  # Not 160 × 120.
    with opened(path) as image:
        assert image.size == (1500, 1000)
    shown = load_preview(path, 300)
    assert shown.size == (300, 200) and shown.getpixel((150, 100))[0] > 150
    assert read_info(path).format == "RAW (NEF)" and read_info(path).width == 1500
    assert ThumbnailCache(tmp_path / "cache").get(path) is not None
    assert snapshot_tree(tmp_path / "p") == before


def test_a_raw_file_held_upright(tmp_path):
    path = make_raw(tmp_path / "DSC_2.CR2", DAY, orientation=6)
    assert read_header(path).size == (1000, 1500)
    assert load_preview(path, 300).size == (200, 300)


def test_a_raw_file_without_a_large_picture_is_developed(tmp_path):
    path = make_raw(tmp_path / "DSC_3.DNG", DAY, size=(320, 240))
    with opened(path) as image:
        assert image.size == (32, 32)  # The raw data, half size.
    assert read_header(path).taken_at == DAY


def test_a_broken_raw_file_shows_nothing(tmp_path):
    (tmp_path / "a.nef").write_bytes(b"raw")
    assert read_header(tmp_path / "a.nef").size is None and load_preview(tmp_path / "a.nef", 100) is None


def test_a_version_of_a_raw_file_is_a_jpeg_that_says_its_shot(tmp_path):
    from photospaces.core.edits import Recipe
    from photospaces.core.versions import save_version
    made = save_version(make_raw(tmp_path / "DSC_4.NEF", DAY), Recipe(()))
    header = read_header(made)
    assert (made.name, header.derived_from, header.camera) == ("DSC_4_ps.jpg", "DSC_4.NEF", "NIKON D3200")
    assert header.taken_at == DAY


@pytest.fixture
def twins(tmp_path):
    folder = tmp_path / "p"
    make_photo(folder / "DSC_1.JPG", DAY)
    make_raw(folder / "DSC_1.NEF", DAY)
    make_raw(folder / "DSC_2.NEF", DAY)
    make_photo(folder / "other" / "DSC_2.JPG", DAY)  # Another folder: another shot.
    library = Library()
    library.open_folder(folder)
    return library, {str(e.path.relative_to(folder.resolve())): e for e in library.elements()}


def test_the_raw_file_goes_under_its_picture(twins):
    library, e = twins
    jpeg, raw = e["DSC_1.JPG"], e["DSC_1.NEF"]
    assert library.raw_of(jpeg) is raw and library.picture_of(raw) is jpeg
    assert library.picture_of(e["DSC_2.NEF"]) is None
    originals = Originals(library)
    kept, marks = originals.apply(library.elements())
    assert raw not in kept and len(kept) == 3 and marks == {jpeg.id: RAW_UNDER}
    assert originals.toggle(jpeg)
    kept, marks = originals.apply(library.elements())
    assert len(kept) == 4 and marks == {jpeg.id: RAW_BESIDE, raw.id: RAW}
    assert originals.apply([raw]) == ([raw], {})  # Its picture not in the view: it shows.
    originals.all, originals.shown = True, set()
    assert len(originals.apply(library.elements())[0]) == 4


def test_a_raw_file_read_as_its_thumbnail_is_read_again(tmp_path):
    """Before raw files were read, the size kept was the thumbnail's inside."""
    from photospaces.core.photolibrary import open_universe
    make_raw(tmp_path / "p" / "DSC_1.NEF", DAY)
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    library = Library(engine=engine)
    library.open_folder(tmp_path / "p")
    (raw,) = library.elements()
    library._elements[raw.path] = replace(raw, width=160, height=120)
    library._say([library._elements[raw.path]], "Dates lues")
    again = Library(engine=engine)
    again.add_folder(tmp_path / "p")
    assert again.pending_dates() == [raw.path]
    header = read_header(raw.path)
    again.apply_dates([(raw.path, header.taken_at, header.size, header.camera, None)])
    assert Library(engine=engine).add_folder(tmp_path / "p") and again.get(raw.path).width == 1500
    engine.close()


def test_raw_files_noted_unreadable_are_looked_at_once_more(tmp_path, twins):
    from photospaces.core.faces import FaceCache
    library, e = twins
    cache = FaceCache(tmp_path / "faces.sqlite")
    cache.put([(x, None) for x in e.values()])
    cache.db.execute("PRAGMA user_version = 0")  # As before.
    cache.db.commit()
    again = FaceCache(tmp_path / "faces.sqlite")
    assert {x.name for x in again.pending(library.elements())} == {"DSC_1.NEF", "DSC_2.NEF"}
    again.put([(x, None) for x in e.values()])
    assert FaceCache(tmp_path / "faces.sqlite").pending(library.elements()) == []


def test_the_edits_of_an_iphone_go_with_their_photo():
    from photospaces.core.scan import accompanies
    names = {"img_1.heic", "img_1.aae", "img_2.aae"}
    assert accompanies("IMG_1.AAE", names) and not accompanies("IMG_2.AAE", names)
