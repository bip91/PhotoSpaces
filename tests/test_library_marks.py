"""Migration step 2: ★ lives in the universe (trait Rateable), as operations
of the person, undone through the engine's journal."""

import os
from datetime import datetime

import pytest

from photospaces.core import Index, Library
from photospaces.core.photolibrary import open_universe

from conftest import make_photo


@pytest.fixture
def universe(tmp_path):
    def open_():
        return open_universe(tmp_path / "data", tmp_path / "cache")
    return open_


@pytest.fixture
def lib(photos):
    library = Library()
    library.open_folder(photos)
    return library


def sapin(photos):
    return photos.resolve() / "Noël" / "Sapin.jpg"


def test_star_is_the_top_rating_of_the_element(lib, photos):
    op = lib.set_favorite([sapin(photos)], True)
    assert lib.is_favorite(sapin(photos)) and lib.rating(sapin(photos)) == 3 and lib.stars(sapin(photos)) == 3
    element = lib.get(sapin(photos)).id
    assert lib.engine.get(element).attributes == {"rating": 3}
    name, author, _, kind, before, after = lib.engine.history(element)[-1]
    assert (name, author, kind, before, after) == ("Note : 3 étoiles", lib.author, "update",
                                                    {"rating": None}, {"rating": 3})
    assert lib.engine.db.execute("SELECT author_kind FROM operation WHERE id = ?", (op,)).fetchone()[0] \
        == "human"


def test_nothing_to_change_makes_no_operation(lib, photos):
    lib.set_favorite([sapin(photos)], True)
    last = lib.engine.last_operation()
    assert lib.set_favorite([sapin(photos)], True) is None
    assert lib.engine.last_operation() == last


def test_undo_goes_through_the_journal(lib, photos):
    op = lib.set_favorite([sapin(photos)], True)
    undo = lib.engine.undo(op, lib.author)
    assert not lib.is_favorite(sapin(photos))
    lib.engine.undo(undo, lib.author)
    assert lib.is_favorite(sapin(photos))


def test_star_follows_the_element(lib, photos):
    target = sapin(photos)
    lib.set_favorite([target], True)
    lib.restore(lib.trash([target]).entries)
    assert lib.is_favorite(target)
    make_photo(target, datetime(2023, 12, 25, 18, 0), color="white")
    os.utime(target, (1_700_000_000, 1_700_000_000))
    lib.refresh(photos.resolve())
    assert lib.is_favorite(target)


def test_star_survives_a_restart_without_the_index(photos, universe):
    engine = universe()
    lib = Library(engine=engine)
    lib.open_folder(photos)
    lib.set_favorite([sapin(photos)], True)
    engine.close()
    engine = universe()
    again = Library(engine=engine)
    again.open_folder(photos)
    assert again.is_favorite(sapin(photos))
    assert not again.is_favorite(photos.resolve() / "Noël" / "sans-date.jpg")
    engine.close()


def test_star_on_a_file_not_yet_registered(photos):
    lib = Library()
    root = lib.add_folder(photos)
    lib.refresh(root)  # Files read, identities not given yet.
    assert lib.get(sapin(photos)).id is None
    lib.set_favorite([sapin(photos)], True)
    assert lib.get(sapin(photos)).id is not None and lib.is_favorite(sapin(photos))


def test_an_element_with_a_star_is_kept_when_its_file_vanishes(lib, photos):
    target = sapin(photos)
    lib.set_favorite([target], True)
    element = lib.get(target).id
    target.unlink()
    lib.refresh(photos.resolve())
    assert lib.engine.get(element).attributes == {"rating": 3}


# -- the POC's ★, kept in the index, taken up once ---------------------------------


def seed_poc_favorites(index_path, photos):
    """What the POC left: elements and ★ in the index."""
    lib = Library(Index(index_path))
    lib.open_folder(photos)
    lib.index.set_favorites(photos.resolve(), [sapin(photos)], True)
    lib.index.close()


def test_poc_stars_are_taken_up_once(photos, universe, tmp_path):
    index_path = tmp_path / "index.sqlite"
    seed_poc_favorites(index_path, photos)
    engine = universe()
    lib = Library(Index(index_path), engine=engine)
    lib.open_folder(photos)  # Taken up once the folder is read: the universe knew nothing of it.
    assert lib.is_favorite(sapin(photos))
    ops = engine.db.execute("SELECT name, author_kind FROM operation WHERE name LIKE 'Reprise%'").fetchall()
    assert ops == [("Reprise des ★ du POC : Photos", "system")]
    lib.set_favorite([sapin(photos)], False)  # The person changes their mind.
    lib.close_folder(photos.resolve())
    lib.add_folder(photos)
    assert not lib.is_favorite(sapin(photos))  # Not taken up a second time.
    assert lib.index.load_favorites(photos.resolve()) == {sapin(photos)}  # Never erased.
    lib.index.close()
    engine.close()


def test_a_rating_is_zero_to_three_stars_and_an_old_star_counts_three(lib, photos):
    path = sapin(photos)
    assert lib.stars(path) == 0
    op = lib.set_stars([path], 2)
    assert lib.stars(path) == 2 and lib.rating(path) == 2
    assert lib.set_stars([path], 2) is None  # Nothing changes: nothing to undo.
    lib.set_stars([path], 9)  # Never more than three.
    assert lib.stars(path) == 3
    element = lib.get(path).id
    with lib.engine.operation("POC", "test") as _:
        lib.engine.update(element, {"rating": 5}, expected_rev=lib.engine.get(element).rev)
    assert lib.stars(path) == 3 and lib.is_favorite(path)  # The POC's ★ (and xmp:Rating 5).
    lib.set_stars([path], 0)
    assert lib.stars(path) == 0 and lib.rating(path) is None and op is not None


def test_filter_by_rating_finds_at_least_that_many_stars(lib, photos):
    from photospaces.core.search import Query, RatingCriterion
    from photospaces.core.suggest import Suggester
    from photospaces.core.views import AllSource, LibraryResolver, View
    paths = [e.path for e in lib.elements()][:3]
    lib.set_stars(paths[:1], 1)
    lib.set_stars(paths[1:2], 3)
    assert lib.rated(1) == set(paths[:2]) and lib.rated(2) == {paths[1]}
    two = View(AllSource(), Query((RatingCriterion(2),)))
    assert [e.path for e in two.elements(lib)] == [paths[1]]
    assert RatingCriterion(2).label == "Note : au moins ★★" and RatingCriterion(3).label == "Note : ★★★"
    found = Suggester(lib.elements(), resolver=LibraryResolver(lib)).suggest("Note : ")
    assert [(s.text, s.count) for s in found] == [("Note : au moins ★", 2), ("Note : au moins ★★", 1),
                                                   ("Note : ★★★", 1)]


def test_a_document_checked_with_photos_gets_no_stars(tmp_path):
    from conftest import make_photo
    make_photo(tmp_path / "a.jpg")
    (tmp_path / "menu.pdf").write_bytes(b"%PDF-1.4\n")
    lib = Library()
    lib.open_folder(tmp_path)
    assert lib.set_stars([tmp_path / "a.jpg", tmp_path / "menu.pdf"], 2) is not None
    assert lib.stars(tmp_path / "a.jpg") == 2 and lib.stars(tmp_path / "menu.pdf") == 0
    assert lib.set_stars([tmp_path / "menu.pdf"], 2) is None  # Nothing to rate.
