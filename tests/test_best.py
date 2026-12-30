"""The best photo of some (core/best: the photo of an episode's cell): the
most stars, then the most tags, a version, a camera's, then the middle of
the biggest outing."""

from dataclasses import replace
from datetime import datetime

from photospaces.core.happened import DATABLE
from photospaces.core.located import LOCATABLE
from photospaces.core import Library
from photospaces.core.collections import CONTAINS
from photospaces.core.tags import TAGGED

from conftest import make_photo



def library_of(tmp_path, moments: dict[str, datetime]) -> tuple[Library, dict]:
    for name, moment in moments.items():
        make_photo(tmp_path / f"{name}.jpg", moment)
    library = Library()
    library.open_folder(tmp_path)
    by_name = {e.path.stem: e for e in library.elements()}
    return library, by_name


def in_order(library):
    return library.in_date_order(library.elements())


def test_the_most_starred_first(tmp_path):
    library, p = library_of(tmp_path, {
        "jul1": datetime(2019, 7, 22, 10), "jul2": datetime(2019, 7, 22, 10, 5), "jul3": datetime(2019, 7, 23, 9),
    })
    library.set_stars([p["jul3"].path], 2)
    library.set_stars([p["jul1"].path], 1)
    assert library.best.of(in_order(library)) is p["jul3"]


def test_the_most_tagged_when_as_many_stars(tmp_path):
    library, p = library_of(tmp_path, {"a": datetime(2019, 7, 22, 10), "b": datetime(2019, 7, 22, 10, 5),
                                       "c": datetime(2019, 7, 22, 10, 10)})
    library.set_stars([p["a"].path, p["b"].path], 3)
    LOCATABLE.locate_new(library, [p["b"].id], "Cancale")
    assert library.best.of(in_order(library)) is p["b"]
    library.collections.create_album("Été", [p["a"].id])  # An album counts as a tag.
    DATABLE.put_in_new(library, [p["a"].id], "Vacances", "holidays")
    assert library.best.of(in_order(library)) is p["a"]  # Two tags against one.


def test_without_any_sign_the_middle_of_the_biggest_outing(tmp_path):
    moments = {f"m{i}": datetime(2019, 7, 1, 9, i) for i in range(2)}  # A small outing in the morning…
    moments |= {f"e{i}": datetime(2019, 7, 1, 18, i) for i in range(5)}  # … a bigger one in the evening.
    library, p = library_of(tmp_path, moments)
    assert library.best.of(in_order(library)) is p["e2"]
    library.set_stars([p["m0"].path], 1)
    assert library.best.of(in_order(library)) is p["m0"]  # A star said is above any guess.


def test_a_photo_a_camera_took_before_a_screenshot(tmp_path):
    moments = {f"s{i}": datetime(2019, 7, 1, 9, i) for i in range(5)}  # Screenshots, many…
    moments["photo"] = datetime(2019, 7, 1, 18)  # … and one photo.
    library, p = library_of(tmp_path, moments)
    photo = p["photo"]
    library._elements[photo.path] = replace(photo, camera="NIKON Z 5")  # As its EXIF would say.
    library._elements._changed()
    assert library.best.of(in_order(library)).path == photo.path


def test_always_the_same_photo_until_something_changes(tmp_path):
    library, p = library_of(tmp_path, {"a": datetime(2019, 7, 22, 10), "b": datetime(2019, 7, 22, 10, 5)})
    first = library.best.of(in_order(library))
    assert all(library.best.of(in_order(library)) is first for _ in range(3))
    other = p["b"] if first is p["a"] else p["a"]
    library.set_stars([other.path], 1)
    assert library.best.of(in_order(library)) is other


def test_a_version_before_its_original(tmp_path):
    library, p = library_of(tmp_path, {"IMG_1": datetime(2019, 7, 22, 10)})
    make_photo(tmp_path / "IMG_1_ps.jpg", datetime(2019, 7, 22, 10))
    library.refresh(library.roots[0])
    version = library.get(tmp_path / "IMG_1_ps.jpg")
    library._elements[version.path] = replace(version, derived_from="IMG_1.jpg")  # As its XMP would say.
    library._elements._changed()
    assert library.best.of(in_order(library)).path == version.path


def test_links_are_counted_by_object_in_one_read(tmp_path):
    library, p = library_of(tmp_path, {"a": datetime(2019, 7, 22, 10), "b": datetime(2019, 7, 22, 11)})
    album = library.collections.create_album("Été", [p["a"].id, p["b"].id]).id
    LOCATABLE.locate_new(library, [p["a"].id], "Cancale")
    engine = library.engine
    assert engine.counted(CONTAINS) == {album: 2}
    assert engine.counted(CONTAINS, "target") == {p["a"].id: 1, p["b"].id: 1}
    assert engine.counted(TAGGED) == {p["a"].id: 1}
