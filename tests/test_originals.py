"""Originals under their version (presentation/originals): hidden by default when
the version is in the view, shown one by one by its badge or all of them;
the badges said."""

from dataclasses import replace
from datetime import datetime

from photospaces.core import Library
from photospaces.presentation.originals import BESIDE, ORIGINAL, UNDER, VERSION, Originals

from conftest import make_photo


def library_with_versions(tmp_path):
    for name in ("IMG_1", "IMG_1_ps", "IMG_2", "IMG_3_lzn"):
        make_photo(tmp_path / f"{name}.jpg", datetime(2019, 7, 22, 10))
    library = Library()
    library.open_folder(tmp_path)
    for name, original in (("IMG_1_ps", "IMG_1.jpg"), ("IMG_3_lzn", "IMG_3.jpg")):  # As their XMP would say.
        version = library.get(tmp_path / f"{name}.jpg")
        library._elements[version.path] = replace(version, derived_from=original)
    library._elements._changed()
    return library, {e.path.stem: e for e in library.elements()}


def test_an_original_is_hidden_under_its_version_by_default(tmp_path):
    library, p = library_with_versions(tmp_path)
    originals = Originals(library)
    kept, marks = originals.apply(library.in_date_order(library.elements()))
    assert sorted(e.path.stem for e in kept) == ["IMG_1_ps", "IMG_2", "IMG_3_lzn"]
    assert marks == {p["IMG_1_ps"].id: UNDER, p["IMG_3_lzn"].id: VERSION}  # IMG_3 is not here: a version still.


def test_its_badge_shows_it_beside_then_hides_it_again(tmp_path):
    library, p = library_with_versions(tmp_path)
    originals = Originals(library)
    shown = library.in_date_order(library.elements())
    assert originals.toggle(p["IMG_1_ps"])
    kept, marks = originals.apply(shown)
    assert [e.path.stem for e in kept][:2] == ["IMG_1", "IMG_1_ps"]  # Beside it, by date then name.
    assert (marks[p["IMG_1_ps"].id], marks[p["IMG_1"].id]) == (BESIDE, ORIGINAL)
    originals.toggle(p["IMG_1_ps"])
    assert len(originals.apply(shown)[0]) == 3
    assert not originals.toggle(p["IMG_2"])  # Not a version.


def test_all_of_them_shown(tmp_path):
    library, p = library_with_versions(tmp_path)
    originals = Originals(library)
    originals.all = True
    kept, marks = originals.apply(library.elements())
    assert len(kept) == 4
    assert (marks[p["IMG_1_ps"].id], marks[p["IMG_1"].id]) == (VERSION, ORIGINAL)
    assert not originals.toggle(p["IMG_1_ps"])  # Nothing to show one by one.


def test_an_original_without_its_version_in_the_view_shows(tmp_path):
    library, p = library_with_versions(tmp_path)
    kept, marks = Originals(library).apply([p["IMG_1"], p["IMG_2"]])
    assert kept == [p["IMG_1"], p["IMG_2"]] and marks == {}


# -- the copies of one file (Library.copies) ------------------------------------------

def library_with_copies(tmp_path):
    """« DSC_1 » in two folders, its version in both; « DSC_2 » once; the
    same day, another photo of the same weight."""
    from conftest import make_photo
    import shutil
    day = datetime(2019, 7, 22, 10)
    make_photo(tmp_path / "a" / "DSC_1.jpg", day, size=(640, 480))
    make_photo(tmp_path / "a" / "DSC_1_lzn.jpg", day, size=(320, 240))
    shutil.copytree(tmp_path / "a", tmp_path / "b")
    make_photo(tmp_path / "a" / "DSC_2.jpg", datetime(2019, 7, 23, 10), size=(640, 480))
    library = Library()
    library.open_folder(tmp_path)
    for e in list(library.elements()):
        if e.name == "DSC_1_lzn.jpg":
            library._elements[e.path] = replace(e, derived_from="DSC_1.jpg")
    library._elements._changed()
    return library, {f"{e.path.parent.name}/{e.path.stem}": e for e in library.elements()}


def test_the_copies_of_a_file_are_known(tmp_path):
    library, p = library_with_copies(tmp_path)
    copies = library.copies()
    assert copies[p["b/DSC_1"].id] == (p["a/DSC_1"], p["b/DSC_1"])
    assert p["a/DSC_2"].id not in copies  # The same weight, another moment.


def test_copies_are_shown_once_and_their_badge_shows_the_others(tmp_path):
    from photospaces.presentation.originals import COPY
    library, p = library_with_copies(tmp_path)
    originals = Originals(library)
    view = library.in_date_order(library.elements())
    kept, marks = originals.apply(view)
    assert {e.id for e in kept} == {p["a/DSC_1_lzn"].id, p["a/DSC_2"].id}  # The original under its version too.
    assert marks == {p["a/DSC_1_lzn"].id: UNDER} and originals.copies[p["a/DSC_1_lzn"].path] == "×2 ▸"
    assert originals.toggle_copies(p["a/DSC_1_lzn"])
    kept, _ = originals.apply(view)
    assert {p["a/DSC_1_lzn"].id, p["b/DSC_1_lzn"].id} <= {e.id for e in kept}
    assert originals.copies[p["a/DSC_1_lzn"].path] == "×2 ◂" and originals.copies[p["b/DSC_1_lzn"].path] == COPY
    assert not originals.toggle_copies(p["a/DSC_2"])
    originals.shown.clear()
    kept, _ = originals.apply([p["b/DSC_1"], p["a/DSC_2"]])  # One folder: its copy shows.
    assert kept == [p["b/DSC_1"], p["a/DSC_2"]] and originals.copies == {}
    originals.all = originals.all_copies = True
    assert len(originals.apply(view)[0]) == 5


def test_the_copy_worked_on_is_the_one_shown(tmp_path):
    library, p = library_with_copies(tmp_path)
    library.set_stars([p["b/DSC_1"].path], 2)
    originals = Originals(library)
    kept, _ = originals.apply([p["a/DSC_1"], p["b/DSC_1"]])
    assert [e.id for e in kept] == [p["b/DSC_1"].id]


def test_a_version_and_its_original_shown_by_copies_of_two_folders(tmp_path):
    library, p = library_with_copies(tmp_path)
    library.set_stars([p["b/DSC_1"].path], 2)  # The original of b, the version of a.
    originals = Originals(library)
    view = library.elements()
    assert {e.id for e in originals.apply(view)[0]} == {p["a/DSC_1_lzn"].id, p["a/DSC_2"].id}
    assert originals.toggle(p["a/DSC_1_lzn"])
    assert p["b/DSC_1"].id in {e.id for e in originals.apply(view)[0]}
