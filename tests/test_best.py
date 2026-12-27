"""« Les meilleures » (core/best): one photo per month of a year, or per day
of a month; the most stars, then the most tags, then the middle of the
biggest outing; what the period was."""

from dataclasses import replace
from datetime import datetime

from photospaces.core import Library
from photospaces.core.attributes import by_day, grouping
from photospaces.core.best import cell_grouping, summed_up
from photospaces.core.collections import CONTAINS
from photospaces.core.tags import TAGGED

from conftest import make_photo

BY_YEAR = grouping("Datable.taken_at", "year")
BY_MONTH = grouping("Datable.taken_at", "month")


def library_of(tmp_path, moments: dict[str, datetime]) -> tuple[Library, dict]:
    for name, moment in moments.items():
        make_photo(tmp_path / f"{name}.jpg", moment)
    library = Library()
    library.open_folder(tmp_path)
    by_name = {e.path.stem: e for e in library.elements()}
    return library, by_name


def in_order(library):
    return library.in_date_order(library.elements())


def test_a_year_is_summed_up_by_its_months_a_month_by_its_days():
    assert summed_up(BY_YEAR) and summed_up(BY_MONTH) and not summed_up(by_day())
    assert cell_grouping(BY_YEAR).level.key == "month"
    assert cell_grouping(BY_MONTH).level.key == "day"


def test_one_cell_per_month_with_photos_the_most_starred_first(tmp_path):
    library, p = library_of(tmp_path, {
        "jan1": datetime(2019, 1, 5, 10), "jan2": datetime(2019, 1, 20, 10),
        "jul1": datetime(2019, 7, 22, 10), "jul2": datetime(2019, 7, 22, 10, 5), "jul3": datetime(2019, 7, 23, 9),
    })
    library.set_stars([p["jul3"].path], 2)
    library.set_stars([p["jul1"].path], 1)
    (year,) = BY_YEAR.groups(in_order(library))
    cells = library.best.cells(BY_YEAR, year.elements)
    assert [c.group.title for c in cells] == ["Janvier 2019", "Juillet 2019"]  # No cell for a month without photos.
    assert [len(c.elements) for c in cells] == [2, 3]
    assert cells[1].best is p["jul3"]


def test_the_most_tagged_when_as_many_stars(tmp_path):
    library, p = library_of(tmp_path, {"a": datetime(2019, 7, 22, 10), "b": datetime(2019, 7, 22, 10, 5),
                                       "c": datetime(2019, 7, 22, 10, 10)})
    library.set_stars([p["a"].path, p["b"].path], 3)
    library.places.locate([p["b"].id], name="Cancale")
    assert library.best.of(in_order(library)) is p["b"]
    library.collections.create_album("Été", [p["a"].id])  # An album counts as a tag.
    library.events.create([p["a"].id], "Vacances", "holidays")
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


def test_a_month_band_has_a_cell_per_day_with_what_it_was(tmp_path):
    library, p = library_of(tmp_path, {
        "a": datetime(2019, 7, 22, 10), "b": datetime(2019, 7, 22, 11), "c": datetime(2019, 7, 22, 12),
        "d": datetime(2019, 7, 23, 10), "e": datetime(2019, 7, 31, 10),
    })
    cancale = library.places.locate([p["a"].id, p["b"].id], name="Cancale").id
    library.places.locate([p["d"].id], cancale)
    library.events.create([p["c"].id, p["d"].id], "Fête du port", "party")
    (month,) = BY_MONTH.groups(in_order(library))
    cells = library.best.cells(BY_MONTH, month.elements)
    assert [c.group.value for c in cells] == [d.toordinal() for d in (datetime(2019, 7, 22), datetime(2019, 7, 23), datetime(2019, 7, 31))]
    assert [len(c.elements) for c in cells] == [3, 1, 1]
    assert cells[0].caption == "Cancale"  # Two photos there, one of the party.
    assert cells[1].caption == "Fête du port"  # As many: the event.
    assert cells[2].caption == ""
    assert library.best.caption(month.elements) == "Cancale"  # Three photos there, two of the party.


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
    library.places.locate([p["a"].id], name="Cancale")
    engine = library.engine
    assert engine.counted(CONTAINS) == {album: 2}
    assert engine.counted(CONTAINS, "target") == {p["a"].id: 1, p["b"].id: 1}
    assert engine.counted(TAGGED) == {p["a"].id: 1}
