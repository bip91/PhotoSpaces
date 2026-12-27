"""Originals under their version (core/originals): hidden by default when
the version is in the view, shown one by one by its badge or all of them;
the badges said."""

from dataclasses import replace
from datetime import datetime

from photospaces.core import Library
from photospaces.core.originals import BESIDE, ORIGINAL, UNDER, VERSION, Originals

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
