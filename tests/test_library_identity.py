"""Migration step 1: every file of an opened folder is represented by an
element of the universe, whose identity survives closing, restarting,
the trash and changes of the file's content."""

import os
from datetime import datetime

import pytest

from photospaces.core import Index, Library
from photospaces.core.photolibrary import open_universe
from photospaces.engine import known_files

from conftest import make_photo, snapshot_tree


@pytest.fixture
def universe(tmp_path):
    def open_():
        return open_universe(tmp_path / "data", tmp_path / "cache")
    return open_


def ids(lib):
    return {e.path: e.id for e in lib.elements()}


def test_every_file_gets_an_element_of_its_type(photos):
    lib = Library()
    lib.open_folder(photos)
    assert all(e.id for e in lib.elements())
    types = {e.name: lib.engine.get(e.id).type for e in lib.elements()}
    assert types["IMG_0001.jpg"] == "Photo"
    assert types["clip.mp4"] == "Video"
    assert types["menu.pdf"] == "Document"
    assert len({e.id for e in lib.elements()}) == len(lib)


def test_identity_survives_closing_the_folder(photos):
    lib = Library()
    lib.open_folder(photos)
    before = ids(lib)
    lib.close_folder(photos.resolve())
    lib.open_folder(photos)
    assert ids(lib) == before


def test_identity_survives_a_restart(photos, universe, tmp_path):
    engine = universe()
    lib = Library(index=Index(tmp_path / "index.sqlite"), engine=engine)
    lib.open_folder(photos)
    before = ids(lib)
    lib.index.close()
    engine.close()

    engine = universe()
    again = Library(index=Index(tmp_path / "index.sqlite"), engine=engine)
    again.add_folder(photos)  # From the universe, before reading the disk.
    assert ids(again) == before
    again.refresh(photos.resolve())
    assert ids(again) == before
    engine.close()


def test_identity_without_the_index(photos, universe):
    """The index is a cache: losing it loses no identity."""
    engine = universe()
    lib = Library(engine=engine)
    lib.open_folder(photos)
    before = ids(lib)
    fresh = Library(engine=engine)  # No index at all.
    fresh.open_folder(photos)
    assert ids(fresh) == before


def test_a_modified_file_keeps_its_identity(photos):
    lib = Library()
    lib.open_folder(photos)
    target = photos.resolve() / "Noël" / "Sapin.jpg"
    before = lib.get(target).id
    make_photo(target, datetime(2023, 12, 25, 18, 0), color="white")  # Same file, new content.
    os.utime(target, (1_700_000_000, 1_700_000_000))
    lib.refresh(photos.resolve())
    assert lib.get(target).id == before


def test_trash_and_restore_keep_the_identity_across_a_refresh(photos):
    lib = Library()
    lib.open_folder(photos)
    target = photos.resolve() / "Noël" / "Sapin.jpg"
    before = lib.get(target).id
    entries = lib.trash([target]).entries
    lib.refresh(photos.resolve())  # The file is in the trash, not gone.
    assert lib.engine.get(before) is not None
    lib.restore(entries)
    assert lib.get(target).id == before


def test_emptying_the_trash_forgets_the_file(photos):
    lib = Library()
    lib.open_folder(photos)
    target = photos.resolve() / "Noël" / "Sapin.jpg"
    element = lib.get(target).id
    lib.trash([target])
    lib.empty_trash()
    lib.refresh(photos.resolve())
    assert lib.engine.get(element) is None


def test_a_file_removed_outside_is_forgotten(photos):
    lib = Library()
    lib.open_folder(photos)
    target = photos.resolve() / "Noël" / "Sapin.jpg"
    element = lib.get(target).id
    target.unlink()
    lib.refresh(photos.resolve())
    assert lib.engine.get(element) is None
    assert "Noël/Sapin.jpg" not in known_files(lib.engine, lib.volume_of(photos.resolve()))


def test_a_file_renamed_or_moved_outside_keeps_its_identity(photos):
    """A rename or a move inside the folder keeps the file's size and time:
    the same file, its element and its work kept, its check too."""
    lib = Library()
    lib.open_folder(photos)
    root = photos.resolve()
    old = root / "Noël" / "Sapin.jpg"
    element = lib.get(old).id
    lib.set_stars([old], 2)
    lib.selection.set_checked(old, True)
    old.rename(old.with_name("Sapin de Noël.jpg"))
    result = lib.refresh(root)
    assert (result.moved, result.added, result.removed) == (1, 0, 0)
    renamed = lib.get(old.with_name("Sapin de Noël.jpg"))
    assert renamed.id == element and lib.rating(renamed.path) == 2
    assert renamed.path in lib.selection and old not in lib.selection
    moved = root / "2024 Bretagne" / "Sapin de Noël.jpg"
    renamed.path.rename(moved)
    assert lib.refresh(root).moved == 1 and lib.get(moved).id == element
    assert "2024 Bretagne/Sapin de Noël.jpg" in lib.files_known(root)
    assert lib.get(moved).taken_at == renamed.taken_at  # Read already: not again.
    assert moved not in lib.pending_dates()


def test_two_files_alike_are_not_guessed(photos):
    """Two new files with the size and time of the one gone: no guess."""
    import shutil
    lib = Library()
    lib.open_folder(photos)
    root = photos.resolve()
    old = root / "Noël" / "Sapin.jpg"
    element = lib.get(old).id
    shutil.copy2(old, root / "a.jpg")
    shutil.copy2(old, root / "b.jpg")
    old.unlink()
    assert lib.refresh(root).moved == 0
    lib.register_identities(root)
    assert element not in {lib.get(root / "a.jpg").id, lib.get(root / "b.jpg").id}


def test_registering_writes_nothing_in_the_photo_folders(photos, universe):
    before = snapshot_tree(photos)
    engine = universe()
    lib = Library(engine=engine)
    lib.open_folder(photos)
    lib.refresh(photos.resolve())
    engine.close()
    assert snapshot_tree(photos) == before


def test_registration_by_batches(photos):
    lib = Library()
    root = lib.add_folder(photos)
    lib.refresh(root)
    total = len(lib.pending_identities(root))
    assert total == len(lib)
    assert lib.register_identities(root, limit=3) == 3
    assert len(lib.pending_identities(root)) == total - 3
    while lib.register_identities(root, limit=3):
        pass
    assert all(e.id for e in lib.elements())
